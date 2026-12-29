"""Bot behaviour: whitelist by invite, consent, routing, logs without PII (Phase 3)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from bot_harness import Harness, make_harness

from linguabit.agents.base import FAILURE_MESSAGE
from linguabit.bot import messages
from linguabit.bot.audio import Transcript
from linguabit.bot.store import InviteStore, MemberStore
from linguabit.llm.types import LLMRequest, LLMUnavailableError

ANA = 700001
BRUNO = 700002


def test_uninvited_person_gets_the_guide_message_and_nothing_is_stored(h: Harness) -> None:
    assert h.say(ANA, "Oi, quero aprender") == [messages.NOT_INVITED]
    assert h.say(ANA, "/start") == [messages.NOT_INVITED]
    assert h.say(ANA, "/start ERRADO99") == [messages.INVALID_INVITE]
    assert len(MemberStore(h.layout)) == 0
    assert h.pseudo(ANA).encode() not in h.all_bytes()
    assert h.client.requests == []


def test_onboarding_then_invite_is_single_use(h: Harness) -> None:
    code = InviteStore(h.layout).create()
    assert code.encode() not in h.layout.invites.read_bytes()  # stored as a hash only
    assert h.say(ANA, f"/start {code}") == [messages.ASK_ADULT]
    assert h.say(ANA, "talvez") == [messages.ASK_YES_NO]
    assert h.say(ANA, "sim") == [h.bot.consent_text()]
    assert h.say(ANA, "sim") == [messages.ASK_LANGUAGE]
    assert h.say(ANA, "9") == [messages.LANGUAGE_RETRY]
    assert h.say(ANA, "1") == [messages.ASK_TARGET]
    assert h.say(ANA, "3") == [messages.TARGET_RETRY]
    assert h.say(ANA, "1") == [messages.READY]
    member = h.bot.members.get(h.pseudo(ANA))
    assert member is not None and member.native_language == "es" and member.consent_study_at
    assert member.target_language == "pt"
    assert h.say(BRUNO, f"/start {code}") == [messages.INVALID_INVITE]
    assert str(ANA).encode() not in h.all_bytes()  # chat_id never written to disk


def test_minor_or_no_consent_leaves_no_trace(h: Harness) -> None:
    code = InviteStore(h.layout).create()
    h.say(ANA, f"/start {code}")
    assert h.say(ANA, "não") == [messages.NOT_ADULT]
    code2 = InviteStore(h.layout).create()
    h.say(BRUNO, f"/start {code2}")
    h.say(BRUNO, "sim")
    assert h.say(BRUNO, "no") == [messages.CONSENT_DECLINED]
    assert len(MemberStore(h.layout)) == 0
    data = h.all_bytes()
    assert h.pseudo(ANA).encode() not in data and h.pseudo(BRUNO).encode() not in data


def test_no_llm_before_consent(h: Harness) -> None:
    code = InviteStore(h.layout).create()
    h.say(ANA, f"/start {code}")
    assert h.say(ANA, "/ajuda") == [messages.HELP]
    h.say(ANA, "Ontem eu comprei el leite")
    assert h.client.requests == []


def test_frustration_goes_to_welcome_then_practice_to_correction(h: Harness) -> None:
    h.onboard(ANA)
    replies = h.say(ANA, "no consigo, nunca vou falar bem")
    assert replies[0] == "Calma, você está indo bem."
    replies = h.say(ANA, "Ontem eu fui no mercado e comprei el leite")
    assert "el leite → o leite" in replies[0]
    # The conversation keeps going after the correction, instead of ending at "next step".
    assert replies[1] == "Que bom que você foi ao mercado.\n\nO que mais você comprou?"
    assert [r.task for r in h.client.requests] == ["welcome", "correction", "conversation"]
    assert h.bot.errors.top(h.pseudo(ANA)) == [("artigo", 1)]


def _payload(request: LLMRequest) -> str:
    return " ".join(m.content for m in request.messages)


def test_english_learner_gets_english_correction_and_audio(h: Harness) -> None:
    h.onboard(ANA, target="2")
    member = h.bot.members.get(h.pseudo(ANA))
    assert member is not None and member.target_language == "en"
    h.say(ANA, "I have 30 years and I work with computers")
    assert [r.task for r in h.client.requests] == ["correction", "conversation"]
    for request in h.client.requests:
        assert '"target_language": "en"' in _payload(request)
    h.voice(ANA)
    assert h.transcriber.languages == ["en"]


def test_english_unclear_audio_is_echoed_in_english(h: Harness) -> None:
    h.onboard(ANA, target="2")
    h.transcriber.result = Transcript("I work with data", 0.3, 5)
    assert h.voice(ANA) == [messages.audio_unclear("I work with data", "en")]
    assert messages.audio_unclear("x", "en").startswith("I understood only part")


def test_correction_still_arrives_when_the_conversation_fails() -> None:
    import tempfile

    from bot_harness import CORRECTION, WELCOME

    from fakes import Answer

    def down(request: LLMRequest) -> dict[str, str]:
        raise LLMUnavailableError("conversation provider down")

    answers: dict[str, Answer] = {
        "welcome": WELCOME,
        "correction": CORRECTION,
        "conversation": down,
    }
    h = make_harness(Path(tempfile.mkdtemp()), answers)
    h.onboard(ANA)
    replies = h.say(ANA, "Ontem eu comprei el leite")
    assert replies[:-1] == [messages.RETRYING]  # told once while the conversation is retried
    assert "el leite → o leite" in replies[-1]
    assert "Próximo passo: Repita la frase completa" in replies[-1]


def test_idioma_switches_the_study_language(h: Harness) -> None:
    h.onboard(ANA)
    assert h.say(ANA, "/idioma") == [messages.ASK_TARGET]
    assert h.say(ANA, "inglês") == [messages.READY_EN]
    assert h.say(ANA, "/start") == [messages.READY_EN]
    assert h.say(ANA, "/idioma") == [messages.ASK_TARGET]
    assert h.say(ANA, "1") == [messages.READY]
    member = h.bot.members.get(h.pseudo(ANA))
    assert member is not None and member.target_language == "pt"


def test_portuguese_is_the_default_for_members_stored_before_the_choice(h: Harness) -> None:
    h.onboard(ANA)
    raw = json.loads(h.layout.members.read_text(encoding="utf-8"))
    for value in raw.values():
        value.pop("target_language")
    h.layout.members.write_text(json.dumps(raw), encoding="utf-8")
    member = MemberStore(h.layout).get(h.pseudo(ANA))
    assert member is not None and member.target_language == "pt"


def test_logs_and_costs_hold_metadata_only(h: Harness) -> None:
    h.onboard(ANA)
    pii_text = (
        "Meu nome é Rosa Quispe, email rosa.quispe@example.com, "  # pii-scan: synthetic
        "tel 11 98765-4321"  # pii-scan: synthetic
    )
    h.say(ANA, pii_text)
    data = h.all_bytes().decode("utf-8")
    for fragment in ("Rosa", "Quispe", "example.com", "98765", str(ANA), "Meu nome"):
        assert fragment not in data, fragment
    events = [json.loads(x) for x in h.layout.events.read_text(encoding="utf-8").splitlines()]
    assert {e["pseudo"] for e in events} == {h.pseudo(ANA)}
    costs = [json.loads(x) for x in h.layout.costs.read_text(encoding="utf-8").splitlines()]
    assert costs and costs[0]["pseudo"] == h.pseudo(ANA)
    assert any("Custo estimado" in p for p in h.printed)  # shown to the admin (R7)
    assert "Rosa" not in " ".join(h.client.sent("correction"))  # scrubbed before the LLM


def test_retry_message_once_then_failure_is_not_silent(tmp_path: Path) -> None:
    def down(_r: LLMRequest) -> dict[str, object]:
        raise LLMUnavailableError("overloaded")

    h = make_harness(tmp_path, {"correction": down, "conversation": down})  # provider down
    h.onboard(ANA)
    replies = h.say(ANA, "Eu tem trinta anos")
    assert replies == [messages.RETRYING, FAILURE_MESSAGE]  # told once, then the failure
    assert h.queue.items and h.queue.items[0][0] == "correction"


def test_unknown_command_cv_and_stickers(h: Harness) -> None:
    h.onboard(ANA)
    assert h.say(ANA, "/foo") == [messages.UNKNOWN_COMMAND]
    assert h.say(ANA, "Quero fazer meu currículo") == [messages.CV_NOT_HERE]
    assert h.say(ANA, sticker={"file_id": "x"}) == [messages.UNSUPPORTED_MESSAGE]


def test_group_messages_are_ignored(h: Harness) -> None:
    h.bot.handle_update(
        {"update_id": 1, "message": {"chat": {"id": -5, "type": "group"}, "text": "/start X"}}
    )
    assert h.sent == []


def test_offline_notice_once_for_old_messages(h: Harness) -> None:
    h.onboard(ANA)
    old = int(time.time()) - 3600
    first = h.say(ANA, "Eu tem trinta anos", date=old)
    second = h.say(ANA, "Eu tem trinta anos", date=old)
    assert first[0] == messages.WAS_OFFLINE
    assert messages.WAS_OFFLINE not in second


def test_consent_names_the_configured_providers_and_voice() -> None:
    gemini_only = messages.consent(["gemini"], gemini_free=True, voice=True)
    assert "Anthropic" not in gemini_only
    assert "vai para o Google Gemini" in gemini_only
    assert "pode usar o texto para melhorar os modelos" in gemini_only
    assert "/voz" in gemini_only

    auto = messages.consent(["anthropic", "ollama", "gemini"], gemini_free=False, voice=False)
    assert "vai para a Anthropic" in auto
    assert "um modelo que roda neste computador e, depois, o Google Gemini" in auto
    assert "melhorar os modelos" not in auto  # paid tier: no training use
    assert "/voz" not in auto


def test_consent_on_a_cloud_server_does_not_claim_data_stays_local() -> None:
    cloud = messages.consent(["ollama", "gemini"], gemini_free=True, voice=True, cloud=True)
    assert "servidor alugado na internet" in cloud
    assert "transcrito nesse servidor" in cloud
    assert "neste computador" not in cloud
    assert "não sai daqui" not in cloud


def test_bot_refuses_an_unknown_hosting_value() -> None:
    from linguabit.cli import run_bot

    said: list[str] = []
    env = {
        "TELEGRAM_BOT_TOKEN": "test",
        "LINGUABIT_PSEUDONYM_KEY": "x" * 16,
        "LINGUABIT_HOSTING": "nuvem",
    }
    assert run_bot(env, said.append) == 2
    assert "LINGUABIT_HOSTING" in said[0]


def test_failed_correction_still_continues_the_conversation() -> None:
    import tempfile

    from bot_harness import CONVERSATION, WELCOME

    from fakes import Answer

    bad = {"acknowledgement": "", "corrections": []}  # invalid output: the correction fails
    answers: dict[str, Answer] = {
        "welcome": WELCOME,
        "correction": bad,
        "conversation": CONVERSATION,
    }
    h = make_harness(Path(tempfile.mkdtemp()), answers)
    h.onboard(ANA)
    replies = h.say(ANA, "Ontem eu comprei el leite")
    assert replies == ["Que bom que você foi ao mercado.\n\nO que mais você comprou?"]
    events = [json.loads(x) for x in h.layout.events.read_text(encoding="utf-8").splitlines()]
    assert events[-1]["reason"].startswith("no_correction:")
