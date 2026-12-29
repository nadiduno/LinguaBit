"""Bot logic: one Telegram update in, replies out (spec 1.6, D3, D8, D9).

Flow for a new person: ``/start CODE`` (single-use invite from the admin) -> adult check ->
consent (study) -> native language -> study language (Portuguese or English for IT) -> ready.
``/idioma`` changes the study language later. Without consent the bot answers only /start and
/ajuda. Every failure is answered with a message from the inclusive-language guide; none is
silent. Logs carry the pseudonym and metadata only.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from linguabit.agents.base import AgentContext, AgentFailure
from linguabit.agents.language import (
    ConversationInput,
    ConversationOutput,
    CorrectionInput,
    WelcomeInput,
    converse,
    correct,
    exercises,
    welcome,
)
from linguabit.bot import messages
from linguabit.bot.audio import AudioInfo, Transcriber, process_audio
from linguabit.bot.store import (
    CostLedger,
    DataLayout,
    EventLog,
    InviteStore,
    Member,
    MemberStore,
    erase_person,
)
from linguabit.bot.voice import Speaker, speech_text
from linguabit.llm.resilient import ResilientLLM
from linguabit.pedagogy.error_log import ErrorLog
from linguabit.router import route
from linguabit.safety.pseudonym import pseudonym

Send = Callable[[int, str], None]
Download = Callable[[str], bytes]
Typing = Callable[[int], None]
SendVoice = Callable[[int, bytes], None]

YES = {"sim", "s", "si", "sí", "yes", "y", "oui", "wi", "نعم", "1"}
NO = {"não", "nao", "n", "no", "non", "non.", "لا", "2"}
LANGUAGE_CHOICES = {
    "1": "es",
    "2": "ar",
    "3": "ht",
    "4": "fr",
    "5": "pt",
    "6": "en",
    "español": "es",
    "espanol": "es",
    "العربية": "ar",
    "kreyòl": "ht",
    "kreyol": "ht",
    "français": "fr",
    "francais": "fr",
    "português": "pt",
    "portugues": "pt",
    "english": "en",
}
TARGET_CHOICES = {
    "1": "pt",
    "2": "en",
    "português": "pt",
    "portugues": "pt",
    "inglês": "en",
    "ingles": "en",
    "english": "en",
}
OFFLINE_GRACE_S = 120
MAX_SPOKEN_CHARS = 600  # about 40 s of speech; longer replies stay text only
# People without consent are never logged under a pseudonym (R4): not even that they wrote.
ANONYMOUS = "-"


def _answer(text: str) -> str:
    return text.strip().lower().rstrip(".!")


@dataclass
class Bot:
    layout: DataLayout
    llm: ResilientLLM
    pseudonym_key: bytes
    send: Send
    download: Download
    transcriber: Transcriber
    ledger: CostLedger | None = None
    typing: Typing | None = None  # "typing..." while transcribing or calling the LLM
    speaker: Speaker | None = None  # text to speech for voice replies (ADR-0010)
    send_voice: SendVoice | None = None
    cloud: bool = False  # hosted on a rented server: changes the privacy notice (ADR-0011)
    started_at: float = field(default_factory=time.time)
    level: Literal["A1", "A2", "B1", "B2"] = "B1"
    members: MemberStore = field(init=False)
    invites: InviteStore = field(init=False)
    errors: ErrorLog = field(init=False)
    events: EventLog = field(init=False)
    _offline_noticed: set[str] = field(default_factory=set, init=False)

    def __post_init__(self) -> None:
        self.members = MemberStore(self.layout)
        self.invites = InviteStore(self.layout)
        self.errors = ErrorLog(self.layout.error_log)
        self.events = EventLog(self.layout)

    def consent_text(self) -> str:
        """The privacy notice for the chain and voice actually configured (R4)."""
        clients = [self.llm.primary, *self.llm.fallbacks]
        return messages.consent(
            [c.name for c in clients],
            gemini_free=any(c.name == "gemini" and getattr(c, "free_tier", False) for c in clients),
            voice=self.speaker is not None,
            cloud=self.cloud,
        )

    # --- entry point ----------------------------------------------------------------------
    def handle_update(self, update: dict[str, Any]) -> None:
        message = update.get("message")
        if not isinstance(message, dict):
            return
        chat = message.get("chat") or {}
        if chat.get("type") != "private" or "id" not in chat:
            return  # groups are out of scope: never read other people's messages
        chat_id = int(chat["id"])
        pseudo = pseudonym(str(chat_id), self.pseudonym_key)
        if self.ledger is not None:
            self.ledger.current = pseudo

        def reply(text: str) -> None:
            self.send(chat_id, text)

        def busy() -> None:
            if self.typing is not None:
                self.typing(chat_id)

        def voice(data: bytes) -> None:
            if self.send_voice is not None:
                self.send_voice(chat_id, data)

        member = self.members.get(pseudo)
        if member is not None and member.stage == "ready":
            self._notice_offline(message, pseudo, reply)
        text = message.get("text")
        if isinstance(text, str) and text.startswith("/"):
            self._command(text, pseudo, member, reply)
            return
        if member is None:
            self.events.write(ANONYMOUS, "not_invited")
            reply(messages.NOT_INVITED)
            return
        if member.stage != "ready":
            self._onboarding(text, pseudo, member, reply)
            return
        if isinstance(text, str) and text.strip():
            busy()
            self._study(text.strip(), pseudo, member, reply, kind="text")
            return
        info = AudioInfo.from_message(message)
        if info is not None:
            self._audio(info, pseudo, member, reply, busy, voice)
            return
        reply(messages.UNSUPPORTED_MESSAGE)

    # --- commands -------------------------------------------------------------------------
    def _command(
        self, text: str, pseudo: str, member: Member | None, reply: Callable[[str], None]
    ) -> None:
        command, _, arg = text.partition(" ")
        command = command.split("@", 1)[0].lower()
        if command == "/ajuda":
            reply(messages.HELP)
        elif command == "/voz" and member is not None and member.stage == "ready":
            member.voice_replies = not member.voice_replies
            self.members.put(pseudo, member)
            reply(messages.VOICE_ON if member.voice_replies else messages.VOICE_OFF)
        elif command == "/idioma" and member is not None and member.stage == "ready":
            member.stage = "target"
            self.members.put(pseudo, member)
            reply(messages.ASK_TARGET)
        elif command == "/start":
            self._start(arg.strip(), pseudo, member, reply)
        elif command == "/apagar_meus_dados" and member is not None:
            if member.stage != "erase_confirm":
                member.previous_stage = member.stage
            member.stage = "erase_confirm"
            self.members.put(pseudo, member)
            reply(messages.ERASE_CONFIRM)
        elif command == "/apagar_meus_dados":
            reply(messages.ERASE_DONE)  # nothing stored about this person
        elif member is None:
            reply(messages.NOT_INVITED)
        else:
            reply(messages.UNKNOWN_COMMAND)

    def _start(
        self, code: str, pseudo: str, member: Member | None, reply: Callable[[str], None]
    ) -> None:
        if member is not None and member.stage == "ready":
            reply(messages.ready(member.target_language))
            return
        if member is None:
            if not code:
                reply(messages.NOT_INVITED)
                return
            if not self.invites.redeem(code):
                self.events.write(ANONYMOUS, "invite_invalid")
                reply(messages.INVALID_INVITE)
                return
            member = Member()
            self.members.put(pseudo, member)
            self.events.write(pseudo, "invite_redeemed")
        member.stage = "adult"
        self.members.put(pseudo, member)
        reply(messages.ASK_ADULT)

    # --- onboarding and deletion ----------------------------------------------------------
    def _onboarding(
        self, text: Any, pseudo: str, member: Member, reply: Callable[[str], None]
    ) -> None:
        answer = _answer(text) if isinstance(text, str) else ""
        if member.stage == "erase_confirm":
            if isinstance(text, str) and text.strip().upper().rstrip(".!") == messages.ERASE_WORD:
                erase_person(self.layout, pseudo, self.members, self.errors)
                reply(messages.ERASE_DONE)
            else:
                member.stage = member.previous_stage or "ready"
                member.previous_stage = None
                self.members.put(pseudo, member)
                reply(messages.ERASE_CANCELLED)
            return
        if member.stage == "adult":
            if answer in YES:
                member.adult_confirmed = True
                member.stage = "consent"
                self.members.put(pseudo, member)
                reply(self.consent_text())
            elif answer in NO:
                erase_person(self.layout, pseudo, self.members, self.errors)
                reply(messages.NOT_ADULT)
            else:
                reply(messages.ASK_YES_NO)
        elif member.stage == "consent":
            if answer in YES:
                member.consent_study_at = datetime.now(UTC).date().isoformat()
                member.stage = "language"
                self.members.put(pseudo, member)
                self.events.write(pseudo, "consent_study")
                reply(messages.ASK_LANGUAGE)
            elif answer in NO:
                erase_person(self.layout, pseudo, self.members, self.errors)
                reply(messages.CONSENT_DECLINED)
            else:
                reply(messages.ASK_YES_NO)
        elif member.stage == "language":
            lang = LANGUAGE_CHOICES.get(answer)
            if lang is None:
                reply(messages.LANGUAGE_RETRY)
                return
            member.native_language = lang
            member.stage = "target"
            self.members.put(pseudo, member)
            reply(messages.ASK_TARGET)
        elif member.stage == "target":
            target = TARGET_CHOICES.get(answer)
            if target is None:
                reply(messages.TARGET_RETRY)
                return
            member.target_language = target
            member.stage = "ready"
            self.members.put(pseudo, member)
            self.events.write(pseudo, "target_language", lang=target)
            reply(messages.ready(target))

    def _notice_offline(
        self, message: dict[str, Any], pseudo: str, reply: Callable[[str], None]
    ) -> None:
        sent_at = message.get("date")
        if (
            isinstance(sent_at, int)
            and sent_at < self.started_at - OFFLINE_GRACE_S
            and pseudo not in self._offline_noticed
        ):
            self._offline_noticed.add(pseudo)
            reply(messages.WAS_OFFLINE)

    # --- audio ----------------------------------------------------------------------------
    def _audio(
        self,
        info: AudioInfo,
        pseudo: str,
        member: Member,
        reply: Callable[[str], None],
        busy: Callable[[], None],
        voice: Callable[[bytes], None],
    ) -> None:
        try:
            result = process_audio(
                info,
                self.download,
                self.layout,
                pseudo,
                self.transcriber,
                on_transcribing=busy,
                language=member.target_language,
            )
        except Exception as exc:  # transcriber missing or crashed: tell the person, queue it
            self.llm.review_queue.enqueue("audio", f"transcriber:{type(exc).__name__}")
            self.events.write(pseudo, "audio_failed", reason=type(exc).__name__)
            reply(messages.AUDIO_UNAVAILABLE)
            return
        if result.confidence is None:  # refused before transcription (format, size)
            self.events.write(pseudo, "audio", reason=result.reason)
        else:
            self.events.write(pseudo, "audio", reason=result.reason, confidence=result.confidence)
        if result.reply is not None:
            reply(result.reply)
            return
        if result.text is None:
            return
        if result.heard is not None:
            reply(result.heard)
        busy()  # transcription took a while; keep "typing..." on while the LLM answers
        self._study(result.text, pseudo, member, reply, kind="audio", voice=voice)

    # --- study ----------------------------------------------------------------------------
    def _study(
        self,
        text: str,
        pseudo: str,
        member: Member,
        reply: Callable[[str], None],
        kind: str,
        voice: Callable[[bytes], None] | None = None,
    ) -> None:
        native: Any = member.native_language
        target: Any = member.target_language
        r = route(text, native)
        if r.agent == "delete_data":
            self._command("/apagar_meus_dados", pseudo, member, reply)
            return
        if r.agent == "cv":
            self.events.write(pseudo, "message", intent=r.intent, agent="cv", kind=kind)
            reply(messages.CV_NOT_HERE)
            return

        warned = False

        def on_retry() -> None:
            nonlocal warned
            if not warned:
                warned = True
                reply(messages.retrying(member.target_language))

        started = time.monotonic()
        ctx = AgentContext(llm=self.llm)
        previous_hook = self.llm.on_retry
        self.llm.on_retry = on_retry
        spoken: str | None = None
        try:
            lines, spoken, reason = self._run_agent(r.agent, text, native, target, pseudo, ctx)
            for line in lines:
                reply(line)
        except AgentFailure as exc:
            reply(exc.user_message)
            reason = str(exc)[:60]
        finally:
            self.llm.on_retry = previous_hook
        self.events.write(
            pseudo,
            "message",
            intent=r.intent,
            agent=r.agent,
            lang=member.native_language,
            kind=kind,
            length=len(text),
            latency_ms=int((time.monotonic() - started) * 1000),
            reason=reason,
        )
        if ctx.security_events:
            self.events.write(pseudo, "security", count=len(ctx.security_events))
        if spoken and voice is not None and member.voice_replies and self.speaker is not None:
            self._speak(self.speaker, spoken, ctx.personal_values, pseudo, voice)

    def _speak(
        self,
        speaker: Speaker,
        text: str,
        personal: list[str],
        pseudo: str,
        voice: Callable[[bytes], None],
    ) -> None:
        """Voice reply after the text one; a failure never hides the text (it was sent)."""
        clean = speech_text(text, personal)  # R4: no personal data leaves for the TTS
        if not clean or len(clean) > MAX_SPOKEN_CHARS:
            return
        try:
            self.llm.notifier.notify(speaker.estimate(clean))  # R7, before the call
            voice(speaker.speak(clean))
            self.events.write(pseudo, "voice", reason="ok")
        except Exception as exc:  # TTS, encoding or upload: text already delivered
            self.events.write(pseudo, "voice", reason=type(exc).__name__)

    def _run_agent(
        self, agent: str, text: str, native: Any, target: Any, pseudo: str, ctx: AgentContext
    ) -> tuple[list[str], str | None, str]:
        """Text replies, the conversation part that may also be spoken (or None), and the
        outcome for the log ("ok", or what failed while the person still got an answer)."""
        if agent == "welcome":
            w = welcome(WelcomeInput(message=text, native_language=native), ctx)
            return [w.reply, f"Próximo passo: {w.next_step}"], None, "ok"
        if agent == "neurolearning":
            ex = exercises(ctx, self.errors, pseudo, native, self.level, text, target)
            items = [f"{i}. {item.prompt}" for i, item in enumerate(ex.exercises, 1)]
            intro = ex.intro + "\n\n" + "\n".join(items) + f"\n\nDica: {ex.review_tip}"
            return [intro], None, "ok"
        if agent == "conversation":
            c = self._converse(text, native, target, ctx)
            return [c.reply, c.follow_up_question], f"{c.reply} {c.follow_up_question}", "ok"
        # Practice: correct up to 2 points, then keep the conversation going in the study language.
        try:
            out = correct(
                CorrectionInput(message=text, native_language=native, target_language=target),
                ctx,
                self.errors,
                pseudo,
            )
        except AgentFailure as exc:
            # Keep the conversation flowing without the corrections this time (already queued
            # for review); only when the conversation fails too does the person get the error.
            c = self._converse(text, native, target, ctx)
            spoken = f"{c.reply} {c.follow_up_question}"
            return [f"{c.reply}\n\n{c.follow_up_question}"], spoken, f"no_correction:{exc}"[:60]
        lines = [out.acknowledgement]
        lines += [
            f"• {fix.original} → {fix.suggestion}: {fix.explanation}" for fix in out.corrections
        ]
        try:
            c = self._converse(text, native, target, ctx)
        except AgentFailure:  # the correction already helps; fall back to its next step
            lines.append(f"{messages.next_step_label(target)} {out.next_step}")
            return ["\n".join(lines)], None, "ok"
        return (
            ["\n".join(lines), f"{c.reply}\n\n{c.follow_up_question}"],
            f"{c.reply} {c.follow_up_question}",
            "ok",
        )

    def _converse(
        self, text: str, native: Any, target: Any, ctx: AgentContext
    ) -> ConversationOutput:
        return converse(
            ConversationInput(
                message=text,
                native_language=native,
                topic="trabalho",
                level=self.level,
                target_language=target,
            ),
            ctx,
        )
