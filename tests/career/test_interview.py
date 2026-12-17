"""Guided Interview: one question at a time, person's words as evidence, confirmation (R3, R5)."""

from collections.abc import Iterator

from linguabit.agents.base import mentions_sensitive
from linguabit.career.interview import ACTIVITY_QS, OBJECTIVE_Q, run_interview

J1_ANSWERS = [
    "Atendimento ao cliente",
    "Vendo arepas por encomenda",
    "Em Manaus, faz uns 4 anos",
    "Faço as arepas, anoto as vendas num caderno e respondo os pedidos no WhatsApp",
    "Uma vez entreguei 50 arepas para uma festa no prazo",
    "Tenho o caderno e as mensagens",
    "n",
    "Técnica em Administração na Venezuela",
    "Espanhol e português",
]


def scripted(answers: list[str]) -> tuple[Iterator[str], list[str], list[str]]:
    asked: list[str] = []
    told: list[str] = []
    it = iter(answers)
    return it, asked, told


def interview(answers: list[str]):  # type: ignore[no-untyped-def]
    it, asked, told = scripted(answers)

    def ask(question: str) -> str:
        asked.append(question)
        return next(it)

    return run_interview(ask, told.append), asked, told


def test_full_interview_builds_evidence_from_the_persons_words() -> None:
    record, asked, told = interview([*J1_ANSWERS, "s"])
    assert record.confirmado_pela_pessoa and not record.interrompida
    texts = [it.text for it in record.evidence().items]
    assert "Vendo arepas por encomenda." in texts
    assert all(it.source == "entrevista" for it in record.evidence().items)
    assert "Atividade 1: Vendo arepas por encomenda" in told[-1]
    assert asked[0] == OBJECTIVE_Q


def test_no_confirmation_means_no_resume() -> None:
    record, _, told = interview([*J1_ANSWERS, "n"])
    assert not record.confirmado_pela_pessoa
    assert "Nada vai para o currículo" in told[-1]


def test_person_can_stop_and_keep_progress() -> None:
    record, _, told = interview(["Atendimento ao cliente", "Vendo arepas", "parar"])
    assert record.interrompida and not record.confirmado_pela_pessoa
    assert record.objetivo == "Atendimento ao cliente"
    assert "fica guardado" in told[-1]


def test_questions_never_touch_protected_topics_or_suggest_answers() -> None:
    _, asked, _ = interview([*J1_ANSWERS, "s"])
    for question in asked:
        assert not mentions_sensitive(question)
        assert "né?" not in question
    assert len(ACTIVITY_QS) == 5
