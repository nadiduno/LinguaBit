"""Long polling loop (D3): getUpdates with timeout=30, one update at a time, never crash.

The offset is saved after each update, so a restart does not answer the same message twice.
Network errors wait with backoff (up to 60 s). An unexpected error while handling an update
is logged by type only, sent to the review queue and answered with the generic failure text.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any, Protocol

from linguabit.agents.base import FAILURE_MESSAGE
from linguabit.bot.app import Bot
from linguabit.bot.store import DataLayout
from linguabit.bot.telegram_api import TelegramError


class UpdateSource(Protocol):
    def get_updates(self, offset: int | None, timeout: int = ...) -> list[dict[str, Any]]: ...

    def send_message(self, chat_id: int, text: str) -> None: ...


def load_offset(layout: DataLayout) -> int | None:
    if not layout.state.is_file():
        return None
    value = json.loads(layout.state.read_text(encoding="utf-8")).get("offset")
    return int(value) if value is not None else None


def save_offset(layout: DataLayout, offset: int) -> None:
    layout.state.parent.mkdir(parents=True, exist_ok=True)
    layout.state.write_text(json.dumps({"offset": offset}), encoding="utf-8")


def run_polling(
    api: UpdateSource,
    bot: Bot,
    layout: DataLayout,
    stop: Callable[[], bool] = lambda: False,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> None:
    offset = load_offset(layout)
    delay = 1.0
    while not stop():
        try:
            updates = api.get_updates(offset)
        except TelegramError as exc:
            log(f"Telegram indisponível ({exc}); nova tentativa em {delay:.0f} s")
            sleep(delay)
            delay = min(delay * 2, 60.0)
            continue
        delay = 1.0
        for update in updates:
            try:
                bot.handle_update(update)
            except Exception as exc:  # never die on one bad update; never silent
                log(f"Falha ao tratar uma mensagem: {type(exc).__name__}")
                bot.llm.review_queue.enqueue("bot", f"update:{type(exc).__name__}")
                chat_id = (update.get("message") or {}).get("chat", {}).get("id")
                if isinstance(chat_id, int):
                    try:
                        api.send_message(chat_id, FAILURE_MESSAGE)
                    except TelegramError:
                        pass
            offset = int(update["update_id"]) + 1
            save_offset(layout, offset)
