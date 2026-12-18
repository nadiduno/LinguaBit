"""Minimal Telegram Bot API client over httpx2: long polling (D3), send, download.

The token is part of every URL, so errors raised here never carry the URL or the response
body: only the method name and the status code (D11).
"""

from __future__ import annotations

from typing import Any

import httpx2

API_BASE = "https://api.telegram.org"
POLL_TIMEOUT_S = 30
MAX_TEXT = 4096


class TelegramError(Exception):
    """Request failed. The message never contains the token."""


class TelegramAPI:
    def __init__(self, token: str, http: httpx2.Client | None = None) -> None:
        if not token:
            raise TelegramError("missing TELEGRAM_BOT_TOKEN")
        self._token = token
        # The HTTP timeout must outlast the long-poll timeout.
        self._http = http or httpx2.Client(base_url=API_BASE, timeout=POLL_TIMEOUT_S + 15)

    def _call(self, method: str, payload: dict[str, Any]) -> Any:
        try:
            response = self._http.post(f"/bot{self._token}/{method}", json=payload)
        except httpx2.HTTPError as exc:
            raise TelegramError(f"{method}: {type(exc).__name__}") from None
        if response.status_code != 200:
            raise TelegramError(f"{method}: HTTP {response.status_code}")
        body = response.json()
        if not body.get("ok"):
            raise TelegramError(f"{method}: error {body.get('error_code')}")
        return body.get("result")

    def get_updates(
        self, offset: int | None, timeout: int = POLL_TIMEOUT_S
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        result = self._call("getUpdates", payload)
        return list(result) if isinstance(result, list) else []

    def send_typing(self, chat_id: int) -> None:
        """Shows "typing..." for a few seconds; best effort, never blocks a reply."""
        try:
            self._call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except TelegramError:
            pass

    def send_voice(self, chat_id: int, ogg_opus: bytes) -> None:
        """Voice message (OGG/Opus). Multipart upload; errors never carry the token."""
        try:
            response = self._http.post(
                f"/bot{self._token}/sendVoice",
                data={"chat_id": str(chat_id)},
                files={"voice": ("suze.ogg", ogg_opus, "audio/ogg")},
            )
        except httpx2.HTTPError as exc:
            raise TelegramError(f"sendVoice: {type(exc).__name__}") from None
        if response.status_code != 200:
            raise TelegramError(f"sendVoice: HTTP {response.status_code}")

    def send_message(self, chat_id: int, text: str) -> None:
        # Plain text, no parse_mode: model output is never interpreted as markup.
        self._call("sendMessage", {"chat_id": chat_id, "text": text[:MAX_TEXT]})

    def download(self, file_id: str) -> bytes:
        info = self._call("getFile", {"file_id": file_id})
        file_path = info.get("file_path") if isinstance(info, dict) else None
        if not file_path:
            raise TelegramError("getFile: no file_path")
        try:
            response = self._http.get(f"/file/bot{self._token}/{file_path}")
        except httpx2.HTTPError as exc:
            raise TelegramError(f"download: {type(exc).__name__}") from None
        if response.status_code != 200:
            raise TelegramError(f"download: HTTP {response.status_code}")
        return response.content
