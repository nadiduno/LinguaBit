"""Harness for bot tests: a real Bot on a temporary data dir, a scripted LLM and fake Telegram.

Not named conftest.py: tests/conftest.py already owns that module name. The ``h`` fixture is
declared in tests/conftest.py and imports from here.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fakes import Answer, ScriptedClient, scripted_llm
from linguabit.bot import messages
from linguabit.bot.app import Bot
from linguabit.bot.audio import Transcript
from linguabit.bot.store import CostLedger, DataLayout, InviteStore
from linguabit.llm.resilient import MemoryReviewQueue
from linguabit.llm.types import CostEstimate
from linguabit.safety.pseudonym import pseudonym

KEY = b"test-pseudonym-key-0123456789"  # pragma: allowlist secret
OGG = b"OggS" + b"\x00" * 60
WELCOME = {"reply": "Calma, você está indo bem.", "asks_to_continue": True, "next_step": "Respirar"}
CORRECTION = {
    "acknowledgement": "Boa frase! Você usou bem o passado.",
    "corrections": [
        {
            "original": "el leite",
            "suggestion": "o leite",
            "explanation": "En portugués el artículo es 'o'.",
            "category": "artigo",
        }
    ],
    "explanation_language": "es",
    "used_fallback_language": False,
    "next_step": "Repita la frase completa",
    "extra_error_categories": [],
}

CONVERSATION = {
    "reply": "Que bom que você foi ao mercado.",
    "follow_up_question": "O que mais você comprou?",
}


@dataclass
class FakeTranscriber:
    result: Transcript = field(
        default_factory=lambda: Transcript("Ontem eu comprei el leite", 0.9, 8)
    )
    error: Exception | None = None
    calls: list[Path] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)

    def transcribe(self, path: Path, language: str = "pt") -> Transcript:
        self.calls.append(path)
        self.languages.append(language)
        assert path.is_file()  # the raw file exists only during transcription
        if self.error is not None:
            raise self.error
        return self.result


@dataclass
class FakeSpeaker:
    texts: list[str] = field(default_factory=list)
    error: Exception | None = None

    def estimate(self, text: str) -> CostEstimate:
        return CostEstimate(
            task="voice",
            provider="fake",
            model="tts",
            input_tokens=1,
            max_output_tokens=0,
            usd_max=0.0,
        )

    def speak(self, text: str) -> bytes:
        self.texts.append(text)
        if self.error is not None:
            raise self.error
        return b"OggS-voice"


@dataclass
class Harness:
    root: Path
    bot: Bot
    client: ScriptedClient
    transcriber: FakeTranscriber
    sent: list[tuple[int, str]] = field(default_factory=list)
    printed: list[str] = field(default_factory=list)
    typing: list[int] = field(default_factory=list)
    voices: list[tuple[int, bytes]] = field(default_factory=list)
    speaker: FakeSpeaker = field(default_factory=FakeSpeaker)
    audio_bytes: bytes = OGG
    downloads: list[str] = field(default_factory=list)
    _ids: Any = field(default_factory=lambda: itertools.count(1))

    @property
    def layout(self) -> DataLayout:
        return self.bot.layout

    @property
    def queue(self) -> MemoryReviewQueue:
        queue = self.bot.llm.review_queue
        assert isinstance(queue, MemoryReviewQueue)
        return queue

    def say(self, chat_id: int, text: str | None = None, **extra: Any) -> list[str]:
        before = len(self.sent)
        message: dict[str, Any] = {"chat": {"id": chat_id, "type": "private"}, **extra}
        if text is not None:
            message["text"] = text
        self.bot.handle_update({"update_id": next(self._ids), "message": message})
        return [t for c, t in self.sent[before:] if c == chat_id]

    def voice(self, chat_id: int, **voice: Any) -> list[str]:
        data = {"file_id": "f1", "duration": 8, "mime_type": "audio/ogg", "file_size": 64, **voice}
        return self.say(chat_id, voice=data)

    def onboard(self, chat_id: int, language: str = "1", target: str = "1") -> None:
        code = InviteStore(self.layout).create()
        assert self.say(chat_id, f"/start {code}") == [messages.ASK_ADULT]
        assert self.say(chat_id, "sim") == [self.bot.consent_text()]
        assert self.say(chat_id, "Sim.") == [messages.ASK_LANGUAGE]
        assert self.say(chat_id, language) == [messages.ASK_TARGET]
        expected = messages.READY_EN if target == "2" else messages.READY
        assert self.say(chat_id, target) == [expected]

    def pseudo(self, chat_id: int) -> str:
        return pseudonym(str(chat_id), KEY)

    def all_bytes(self) -> bytes:
        return b"".join(p.read_bytes() for p in self.root.rglob("*") if p.is_file())


def make_harness(tmp_path: Path, answers: dict[str, Answer] | None = None) -> Harness:
    llm, client = scripted_llm(
        answers or {"welcome": WELCOME, "correction": CORRECTION, "conversation": CONVERSATION}
    )
    transcriber = FakeTranscriber()
    speaker = FakeSpeaker()
    layout = DataLayout(tmp_path / "data")
    printed: list[str] = []
    ledger = CostLedger(layout, printer=printed.append)
    llm.notifier = ledger
    harness_ref: dict[str, Harness] = {}

    def send(chat_id: int, text: str) -> None:
        harness_ref["h"].sent.append((chat_id, text))

    def download(file_id: str) -> bytes:
        harness_ref["h"].downloads.append(file_id)
        return harness_ref["h"].audio_bytes

    bot = Bot(
        layout=layout,
        llm=llm,
        pseudonym_key=KEY,
        send=send,
        download=download,
        transcriber=transcriber,
        ledger=ledger,
        typing=lambda chat_id: harness_ref["h"].typing.append(chat_id),
        speaker=speaker,
        send_voice=lambda chat_id, data: harness_ref["h"].voices.append((chat_id, data)),
    )
    h = Harness(layout.root, bot, client, transcriber, printed=printed, speaker=speaker)
    harness_ref["h"] = h
    return h
