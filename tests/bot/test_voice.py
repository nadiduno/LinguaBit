"""Voice replies (ADR-0010): only to audio, only the conversation part, no personal data."""

from __future__ import annotations

import base64
import io
import json
import wave

import httpx2
import pytest
from bot_harness import Harness

from linguabit.bot import messages
from linguabit.bot.audio import Transcript
from linguabit.bot.voice import GeminiSpeaker, SpeechError, speech_text, wav_to_ogg_opus

ANA = 700001


def test_audio_gets_text_then_voice_of_the_conversation_part(h: Harness) -> None:
    h.onboard(ANA)
    replies = h.voice(ANA)
    assert "el leite → o leite" in replies[0]  # the correction stays in text
    assert h.speaker.texts == ["Que bom que você foi ao mercado. O que mais você comprou?"]
    assert h.voices == [(ANA, b"OggS-voice")]
    assert any("[voice]" in line for line in h.printed)  # R7 estimate before the TTS call


def test_text_messages_get_no_voice(h: Harness) -> None:
    h.onboard(ANA)
    h.say(ANA, "Ontem eu comprei el leite")
    assert h.voices == [] and h.speaker.texts == []


def test_voz_turns_voice_replies_off_and_on(h: Harness) -> None:
    h.onboard(ANA)
    assert h.say(ANA, "/voz") == [messages.VOICE_OFF]
    h.voice(ANA)
    assert h.voices == []
    assert h.say(ANA, "/voz") == [messages.VOICE_ON]
    h.voice(ANA)
    assert len(h.voices) == 1


def test_tts_failure_keeps_the_text_reply(h: Harness) -> None:
    h.onboard(ANA)
    h.speaker.error = SpeechError("gemini-tts: HTTP 429")
    replies = h.voice(ANA)
    assert len(replies) == 2 and h.voices == []
    events = [json.loads(x) for x in h.layout.events.read_text(encoding="utf-8").splitlines()]
    assert {"event": "voice", "reason": "SpeechError"}.items() <= events[-1].items()


def test_names_never_reach_the_tts(h: Harness) -> None:
    h.onboard(ANA, target="2")
    h.transcriber.result = Transcript(
        "Hello, my name is Rosa Quispe", 0.9, 4
    )  # pii-scan: synthetic
    h.client.answers["conversation"] = lambda request: {
        "reply": "Welcome, [[NOME_1]]! Nice to meet you.",
        "follow_up_question": "What do you do, [[NOME_1]]?",
    }
    replies = h.voice(ANA)
    assert any("Rosa Quispe" in r for r in replies)  # the text reply is restored for the person
    assert h.speaker.texts == ["Welcome! Nice to meet you. What do you do?"]


def test_speech_text_removes_personal_values_and_placeholders() -> None:
    assert speech_text("Welcome, Rosa! Nice to meet you.", ["Rosa"]) == "Welcome! Nice to meet you."
    assert speech_text("Write to rosa@example.com today") == "Write to today"  # pii-scan: synthetic


def _wav(seconds: float = 0.5, rate: int = 24000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buffer.getvalue()


def test_wav_becomes_ogg_opus() -> None:
    pytest.importorskip("av")  # PyAV comes with the "audio" extra, not in CI
    assert wav_to_ogg_opus(_wav())[:4] == b"OggS"


def test_gemini_speaker_sends_key_in_header_and_decodes_audio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        data = base64.b64encode(_wav()).decode()
        part = {"inlineData": {"mimeType": "audio/wav", "data": data}}
        return httpx2.Response(200, json={"candidates": [{"content": {"parts": [part]}}]})

    monkeypatch.setattr("linguabit.bot.voice.wav_to_ogg_opus", lambda wav: b"OggS" + wav[:4])
    http = httpx2.Client(base_url="https://gemini.test", transport=httpx2.MockTransport(handler))
    speaker = GeminiSpeaker(api_key="k-test", http=http)  # pragma: allowlist secret
    assert speaker.speak("Hello") == b"OggSRIFF"
    assert "k-test" not in str(seen[0].url)
    assert seen[0].headers["x-goog-api-key"] == "k-test"  # pragma: allowlist secret
    assert speaker.estimate("Hello").usd_max == 0.0


def test_gemini_speaker_errors_never_carry_the_key() -> None:
    def fail(_r: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(429, json={"error": "quota k-test"})

    http = httpx2.Client(base_url="https://gemini.test", transport=httpx2.MockTransport(fail))
    speaker = GeminiSpeaker(api_key="k-test", http=http)  # pragma: allowlist secret
    with pytest.raises(SpeechError) as info:
        speaker.speak("Hello")
    assert "k-test" not in str(info.value)
