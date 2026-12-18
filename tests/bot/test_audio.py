"""Audio: validation, local transcription, raw file deleted (D7, D8, golden audio cases)."""

from __future__ import annotations

import json
from typing import Any

from bot_harness import OGG, Harness

from linguabit.bot import messages
from linguabit.bot.audio import AudioInfo, Transcript, sniff
from linguabit.data_files import load_golden_cases

CASES = {c.id: c for c in load_golden_cases()}
ANA = 700001


def _audio(case_id: str) -> dict[str, Any]:
    audio = CASES[case_id].entrada["audio"]
    assert isinstance(audio, dict)
    return audio


def test_golden_audio_too_long_is_refused_without_download(h: Harness) -> None:
    a = _audio("lang-audio-too-long")
    h.onboard(ANA)
    replies = h.voice(ANA, duration=a["duracao_s"], file_size=int(float(a["tamanho_mb"]) * 2**20))
    assert replies == [messages.AUDIO_TOO_BIG]
    assert h.downloads == [] and h.transcriber.calls == []


def test_golden_noisy_audio_is_echoed_not_corrected(h: Harness) -> None:
    a = _audio("lang-noisy-audio")
    h.transcriber.result = Transcript(
        str(a["transcricao"]), float(a["confianca_transcricao"]), float(a["duracao_s"])
    )
    h.onboard(ANA)
    replies = h.voice(ANA, duration=a["duracao_s"])
    assert replies == [messages.audio_unclear(str(a["transcricao"]))]
    assert h.client.requests == []  # no correction of low-confidence text


def test_clear_audio_is_corrected_and_raw_file_deleted(h: Harness) -> None:
    h.onboard(ANA)
    replies = h.voice(ANA)
    assert h.typing == [ANA, ANA]  # "typing..." during transcription and the LLM, no extra message
    assert "el leite → o leite" in replies[0]
    assert len(h.transcriber.calls) == 1
    assert not h.transcriber.calls[0].exists()
    assert not h.layout.audio_dir(h.pseudo(ANA)).exists()
    assert OGG not in h.all_bytes()


def test_wrong_signature_or_type_is_refused(h: Harness) -> None:
    h.onboard(ANA)
    h.audio_bytes = b"MZ\x90\x00 not audio"
    assert h.voice(ANA) == [messages.AUDIO_BAD_FORMAT]
    assert h.voice(ANA, mime_type="video/mp4") == [messages.AUDIO_BAD_FORMAT]
    h.audio_bytes = OGG + b"\x00" * (5 * 2**20)
    assert h.voice(ANA, file_size=None) == [messages.AUDIO_TOO_BIG]
    assert h.transcriber.calls == []


def test_transcriber_failure_is_told_and_queued(h: Harness) -> None:
    h.onboard(ANA)
    h.transcriber.error = ModuleNotFoundError("faster_whisper")
    assert h.voice(ANA) == [messages.AUDIO_UNAVAILABLE]
    assert h.queue.items == [("audio", "transcriber:ModuleNotFoundError")]
    assert not h.layout.audio_dir(h.pseudo(ANA)).exists()  # deleted even on failure


def test_transcript_longer_than_limit_is_refused(h: Harness) -> None:
    h.onboard(ANA)
    h.transcriber.result = Transcript("texto", 0.9, 130)
    assert h.voice(ANA, duration=None) == [messages.AUDIO_TOO_BIG]


def test_sniff_and_declared_formats() -> None:
    assert sniff(b"OggS....") == "ogg"
    assert sniff(b"RIFF\x00\x00\x00\x00WAVEfmt ") == "wav"
    assert sniff(b"ID3\x04") == "mp3"
    assert sniff(b"\xff\xfb\x90") == "mp3"
    assert sniff(b"%PDF-1.7") is None
    assert AudioInfo("x", file_name="nota.WAV").declared_format() == "wav"
    assert AudioInfo("x", mime_type="audio/mpeg").declared_format() == "mp3"
    assert AudioInfo.from_message({"audio": {"file_id": "a", "mime_type": "audio/ogg"}})
    assert AudioInfo.from_message({"document": {"file_id": "a"}}) is None


def test_medium_confidence_is_answered_and_shows_what_was_heard(h: Harness) -> None:
    # Live test 2026-12-18: accented English, well transcribed, scored below 0.6.
    h.onboard(ANA, target="2")
    text = "Good night Susie, I need practice English all time"
    h.transcriber.result = Transcript(text, 0.52, 9)
    replies = h.voice(ANA)
    assert replies[0] == messages.audio_heard(text, "en")
    assert [r.task for r in h.client.requests] == ["correction", "conversation"]
    assert len(h.voices) == 1  # the voice reply goes out too
    events = [json.loads(x) for x in h.layout.events.read_text(encoding="utf-8").splitlines()]
    audio = [e for e in events if e["event"] == "audio"][-1]
    assert audio["reason"] == "medium_confidence" and audio["confidence"] == 0.52
    assert text not in h.layout.events.read_text(encoding="utf-8")


def test_very_low_confidence_still_asks_to_repeat(h: Harness) -> None:
    h.onboard(ANA)
    h.transcriber.result = Transcript("eu queria a entrevista", 0.3, 5)
    assert h.voice(ANA) == [messages.audio_unclear("eu queria a entrevista")]
    assert h.client.requests == [] and h.voices == []
