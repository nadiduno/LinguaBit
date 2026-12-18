"""Audio input (D7): validate, transcribe locally, delete the raw file right away.

Raw audio never leaves this computer and never reaches an LLM (SECURITY_AND_LGPD section 1).
Limits: OGG, MP3 or WAV; up to 5 MB and 2 minutes. A low-confidence transcript is echoed back
as a question instead of being corrected (golden case lang-noisy-audio).
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, Literal, Protocol

from linguabit.bot import messages
from linguabit.bot.store import DataLayout

MAX_BYTES = 5 * 1024 * 1024
MAX_SECONDS = 120
# Confidence bands (live test 2026-12-18: accented English transcribed well but below 0.6, so
# every audio ended in "did you say...?" and the conversation stopped):
# >= CONFIDENT: answer; >= LOW_CONFIDENCE: answer and show what was heard; below: ask to repeat.
# The golden noisy case (0.41, inaudible parts) must still be echoed, not corrected.
CONFIDENT = 0.6
LOW_CONFIDENCE = 0.45
AudioFormat = Literal["ogg", "mp3", "wav"]
_MIME: dict[str, AudioFormat] = {
    "audio/ogg": "ogg",
    "audio/opus": "ogg",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/vnd.wave": "wav",
}
_EXTENSIONS: dict[str, AudioFormat] = {
    ".ogg": "ogg",
    ".oga": "ogg",
    ".opus": "ogg",
    ".mp3": "mp3",
    ".wav": "wav",
}


@dataclass(frozen=True)
class AudioInfo:
    """Metadata Telegram sends with a voice note or audio file."""

    file_id: str
    duration_s: int | None = None
    mime_type: str | None = None
    file_size: int | None = None
    file_name: str | None = None

    @classmethod
    def from_message(cls, message: dict[str, Any]) -> AudioInfo | None:
        item = message.get("voice") or message.get("audio")
        if not isinstance(item, dict) or "file_id" not in item:
            return None
        return cls(
            file_id=str(item["file_id"]),
            duration_s=item.get("duration"),
            mime_type=item.get("mime_type"),
            file_size=item.get("file_size"),
            file_name=item.get("file_name"),
        )

    def declared_format(self) -> AudioFormat | None:
        if self.mime_type and self.mime_type.lower() in _MIME:
            return _MIME[self.mime_type.lower()]
        if self.file_name:
            return _EXTENSIONS.get(Path(self.file_name).suffix.lower())
        return None


def sniff(data: bytes) -> AudioFormat | None:
    """Checks the file signature: the declared type alone is not trusted (R6)."""
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    return None


@dataclass(frozen=True)
class Transcript:
    text: str
    confidence: float
    duration_s: float


class Transcriber(Protocol):
    def transcribe(self, path: Path, language: str = "pt") -> Transcript: ...


@dataclass
class FasterWhisperTranscriber:
    """Local transcription with faster-whisper (ADR-0001). Install: ``uv sync --extra audio``.

    The language is forced to what the person studies (``pt`` or ``en``): learners speak with an
    accent, and letting Whisper detect the language would often write a Portuguese answer in
    Spanish spelling.
    """

    model_size: str = "small"

    @cached_property
    def _model(self) -> Any:
        from faster_whisper import WhisperModel  # heavy, optional import

        return WhisperModel(self.model_size, device="cpu", compute_type="int8")

    def transcribe(self, path: Path, language: str = "pt") -> Transcript:
        # The study language, not the native one: the person speaks what they are learning.
        segments, info = self._model.transcribe(str(path), language=language, vad_filter=True)
        texts: list[str] = []
        weighted = 0.0
        total = 0.0
        for seg in segments:
            span = max(float(seg.end) - float(seg.start), 0.01)
            texts.append(str(seg.text).strip())
            prob = math.exp(float(seg.avg_logprob)) * (1.0 - float(seg.no_speech_prob))
            weighted += prob * span
            total += span
        confidence = weighted / total if total else 0.0
        return Transcript(" ".join(t for t in texts if t), confidence, float(info.duration))


@dataclass(frozen=True)
class AudioResult:
    """Either ``text`` to route to the agents, or ``reply`` to send back as is."""

    text: str | None = None
    reply: str | None = None
    reason: str = "ok"
    heard: str | None = None  # "I heard: ..." shown before the answer (medium confidence)
    confidence: float | None = None  # rounded, for tuning the bands; never the text


def process_audio(
    info: AudioInfo,
    download: Callable[[str], bytes],
    layout: DataLayout,
    pseudo: str,
    transcriber: Transcriber,
    on_transcribing: Callable[[], None] | None = None,
    language: str = "pt",
) -> AudioResult:
    declared = info.declared_format()
    if declared is None:
        return AudioResult(reply=messages.AUDIO_BAD_FORMAT, reason="format")
    if (info.duration_s or 0) > MAX_SECONDS or (info.file_size or 0) > MAX_BYTES:
        return AudioResult(reply=messages.AUDIO_TOO_BIG, reason="too_big")

    data = download(info.file_id)
    if len(data) > MAX_BYTES:
        return AudioResult(reply=messages.AUDIO_TOO_BIG, reason="too_big")
    actual = sniff(data)
    if actual is None:
        return AudioResult(reply=messages.AUDIO_BAD_FORMAT, reason="signature")

    folder = layout.audio_dir(pseudo)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}.{actual}"
    if on_transcribing is not None:
        on_transcribing()  # about 0.5 s per second of audio with "small" on a CPU-only i3
    try:
        path.write_bytes(data)
        transcript = transcriber.transcribe(path, language)
    finally:
        path.unlink(missing_ok=True)  # D8: raw audio deleted right after transcription
        if folder.exists() and not any(folder.iterdir()):
            folder.rmdir()

    if transcript.duration_s > MAX_SECONDS:
        return AudioResult(reply=messages.AUDIO_TOO_BIG, reason="too_big")
    text = transcript.text.strip()
    if not text:
        return AudioResult(reply=messages.audio_unclear("…", language), reason="empty")
    confidence = round(transcript.confidence, 2)
    if transcript.confidence < LOW_CONFIDENCE:
        return AudioResult(
            reply=messages.audio_unclear(text, language),
            reason="low_confidence",
            confidence=confidence,
        )
    if transcript.confidence < CONFIDENT:
        return AudioResult(
            text=text,
            heard=messages.audio_heard(text, language),
            reason="medium_confidence",
            confidence=confidence,
        )
    return AudioResult(text=text, confidence=confidence)
