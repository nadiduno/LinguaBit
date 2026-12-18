"""Voice replies: text to speech, sent as a Telegram voice message (ADR-0010).

Only the conversation part of a reply is spoken (the answer and the follow-up question, in the
study language); corrections stay in text so the explanation in the native language can be read.

Provider today: Gemini TTS on the free tier (same key and same R4 warning as ADR-0007). Before
the text leaves the computer, every personal value the agent masked is removed again (the agent
restored them for the text reply), so names never reach the TTS provider. ElevenLabs is the
planned upgrade once the project has funding; Piper is the local, offline alternative.

Encoding needs PyAV, which comes with ``uv sync --extra audio`` (faster-whisper).
"""

from __future__ import annotations

import base64
import io
import re
from collections.abc import Iterable
from typing import Any, Protocol

import httpx2

from linguabit.llm.gemini_client import GEMINI_BASE_URL
from linguabit.llm.types import CostEstimate
from linguabit.safety.pii import scrub

GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
GEMINI_TTS_VOICE = "Kore"

_PLACEHOLDER = re.compile(r"\[\[[A-Z]+_\d+\]\]")


class SpeechError(Exception):
    """TTS or encoding failed. Never carries the text or the API key."""


class Speaker(Protocol):
    def speak(self, text: str) -> bytes:
        """Returns an OGG/Opus voice message for ``text``."""
        ...

    def estimate(self, text: str) -> CostEstimate: ...


def speech_text(text: str, personal_values: Iterable[str] = ()) -> str:
    """The text that may leave the computer: personal data removed, placeholders dropped."""
    out, _ = scrub(text, tuple(v for v in personal_values if v.strip()))
    out = _PLACEHOLDER.sub("", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)  # "Welcome, !" -> "Welcome,!"
    out = re.sub(r",([!?.])", r"\1", out)  # "Welcome,!" -> "Welcome!"
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def wav_to_ogg_opus(wav: bytes) -> bytes:
    """Re-encode WAV (or raw-header PCM) to OGG/Opus, the format of Telegram voice messages."""
    try:
        import av  # heavy, optional: comes with the "audio" extra
    except ModuleNotFoundError as exc:
        raise SpeechError("PyAV missing: uv sync --extra audio") from exc

    source: Any = av.open(io.BytesIO(wav))
    sink_buffer = io.BytesIO()
    sink = av.open(sink_buffer, mode="w", format="ogg")
    stream: Any = sink.add_stream("libopus", rate=48000)
    stream.layout = "mono"
    resampler = av.AudioResampler(format="s16", layout="mono", rate=48000)
    try:
        for frame in source.decode(audio=0):
            for out in resampler.resample(frame):
                for packet in stream.encode(out):
                    sink.mux(packet)
        for out in resampler.resample(None):
            for packet in stream.encode(out):
                sink.mux(packet)
        for packet in stream.encode(None):
            sink.mux(packet)
    finally:
        sink.close()
        source.close()
    return sink_buffer.getvalue()


class GeminiSpeaker:
    """Gemini TTS over REST; the key goes in a header, never in the URL (ADR-0006)."""

    name = "gemini-tts"

    def __init__(
        self,
        api_key: str,
        model: str = GEMINI_TTS_MODEL,
        voice: str = GEMINI_TTS_VOICE,
        http: httpx2.Client | None = None,
        timeout_s: float = 60.0,
    ) -> None:
        self.model = model
        self.voice = voice
        self._http = http or httpx2.Client(base_url=GEMINI_BASE_URL, timeout=timeout_s)
        self._headers = {"x-goog-api-key": api_key}

    def estimate(self, text: str) -> CostEstimate:
        # Free tier only for now (ADR-0007): no cost. A paid tier needs its TTS price first.
        return CostEstimate(
            task="voice",
            provider="gemini",
            model=self.model,
            input_tokens=max(1, len(text) // 4),
            max_output_tokens=0,
            usd_max=0.0,
        )

    def speak(self, text: str) -> bytes:
        body = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}},
            },
        }
        try:
            resp = self._http.post(
                f"/models/{self.model}:generateContent", json=body, headers=self._headers
            )
        except httpx2.HTTPError as exc:
            raise SpeechError(f"gemini-tts: {type(exc).__name__}") from None
        if resp.status_code != 200:
            raise SpeechError(f"gemini-tts: HTTP {resp.status_code}")
        try:
            part = resp.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
            mime = str(part.get("mimeType", ""))
            audio = base64.b64decode(part["data"])
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise SpeechError("gemini-tts: unexpected response") from exc
        if "wav" not in mime:
            raise SpeechError(f"gemini-tts: unsupported audio {mime.split(';')[0]}")
        return wav_to_ogg_opus(audio)
