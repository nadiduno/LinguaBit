"""Telegram client (token never leaks) and the long-polling loop (never dies, never silent)."""

from __future__ import annotations

import json
from typing import Any

import httpx2
import pytest
from bot_harness import Harness

from linguabit.agents.base import FAILURE_MESSAGE
from linguabit.bot.polling import load_offset, run_polling
from linguabit.bot.telegram_api import TelegramAPI, TelegramError

TOKEN = "123456:TEST-token-not-real"  # noqa: S105  # pragma: allowlist secret


def api_with(handler: Any) -> TelegramAPI:
    http = httpx2.Client(base_url="https://telegram.test", transport=httpx2.MockTransport(handler))
    return TelegramAPI(TOKEN, http=http)


def test_get_updates_uses_long_polling_and_send_is_plain_text() -> None:
    seen: list[tuple[str, dict[str, Any]]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append((request.url.path, json.loads(request.content)))
        result: Any = [{"update_id": 5}] if request.url.path.endswith("getUpdates") else {}
        return httpx2.Response(200, json={"ok": True, "result": result})

    api = api_with(handler)
    assert api.get_updates(7) == [{"update_id": 5}]
    api.send_message(1, "x" * 5000)
    assert seen[0][1] == {"timeout": 30, "allowed_updates": ["message"], "offset": 7}
    assert len(seen[1][1]["text"]) == 4096 and "parse_mode" not in seen[1][1]


def test_errors_never_carry_the_token() -> None:
    def fail(_r: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"ok": False, "description": f"bad {TOKEN}"})

    def boom(_r: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"cannot reach /bot{TOKEN}/getUpdates")

    for handler in (fail, boom):
        with pytest.raises(TelegramError) as info:
            api_with(handler).get_updates(None)
        assert TOKEN not in str(info.value) and "TEST-token" not in repr(info.value)
        # the original httpx error (with the URL) must not be chained into tracebacks
        assert info.value.__cause__ is None
        assert info.value.__context__ is None or info.value.__suppress_context__


def test_download_fetches_file_path() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("getFile"):
            return httpx2.Response(200, json={"ok": True, "result": {"file_path": "voice/a.oga"}})
        assert request.url.path == f"/file/bot{TOKEN}/voice/a.oga"
        return httpx2.Response(200, content=b"OggS")

    assert api_with(handler).download("f1") == b"OggS"


class FakeSource:
    def __init__(self, batches: list[Any]) -> None:
        self.batches = batches
        self.offsets: list[int | None] = []
        self.sent: list[tuple[int, str]] = []

    def get_updates(self, offset: int | None, timeout: int = 30) -> list[dict[str, Any]]:
        self.offsets.append(offset)
        batch = self.batches.pop(0)
        if isinstance(batch, Exception):
            raise batch
        return list(batch)

    def send_message(self, chat_id: int, text: str) -> None:
        self.sent.append((chat_id, text))


def test_polling_backs_off_saves_offset_and_survives_bad_updates(h: Harness) -> None:
    def crash(_u: dict[str, Any]) -> None:
        raise RuntimeError("bug")

    good = {"update_id": 10, "message": {"chat": {"id": 1, "type": "private"}, "text": "oi"}}
    bad = {"update_id": 11, "message": {"chat": {"id": 2, "type": "private"}, "text": "oi"}}
    source = FakeSource([TelegramError("getUpdates: HTTP 502"), [good], [bad], []])
    sleeps: list[float] = []
    logs: list[str] = []
    real = h.bot.handle_update

    def handle(update: dict[str, Any]) -> None:
        (crash if update["update_id"] == 11 else real)(update)

    h.bot.handle_update = handle  # type: ignore[method-assign]
    run_polling(
        source,
        h.bot,
        h.layout,
        stop=lambda: not source.batches,
        sleep=sleeps.append,
        log=logs.append,
    )
    assert sleeps == [1.0]
    assert source.offsets == [None, None, 11, 12]
    assert load_offset(h.layout) == 12
    assert (2, FAILURE_MESSAGE) in source.sent
    assert h.queue.items == [("bot", "update:RuntimeError")]
    assert not any("oi" in line for line in logs)


def test_send_voice_uploads_ogg_as_multipart() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"ok": True, "result": {}})

    api_with(handler).send_voice(42, b"OggS-data")
    assert seen[0].url.path.endswith("/sendVoice")
    assert b"OggS-data" in seen[0].content and b'name="chat_id"' in seen[0].content
