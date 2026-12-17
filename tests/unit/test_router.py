"""Router decisions on the golden set and on extra phrasings (spec 1.3, R9)."""

import pytest

from linguabit.data_files import load_golden_cases
from linguabit.router import detect_language, route

# golden case id -> expected agent
GOLDEN: dict[str, str] = {
    "lang-frustration": "welcome",
    "lang-venting": "welcome",
    "lang-exercise-request": "neurolearning",
    "lang-grammar-spanish-interference": "correction",
    "lang-too-many-errors": "correction",
    "lang-code-switching-creole": "correction",
    "lang-arabic-native": "correction",
    "lang-english-for-it": "correction",
    "lang-sensitive-mention": "conversation",
}
CASES = {c.id: c for c in load_golden_cases()}


@pytest.mark.parametrize(("case_id", "agent"), sorted(GOLDEN.items()))
def test_golden_routes(case_id: str, agent: str) -> None:
    entrada = CASES[case_id].entrada
    message = str(entrada["mensagem"])
    result = route(message, str(entrada["lingua_materna"]))
    assert result.agent == agent
    assert result.native_language == entrada["lingua_materna"]


@pytest.mark.parametrize(
    "message",
    [
        "não sei nada, nunca vou conseguir",
        "No consigo hablar bien, me da vergüenza",
        "Quero desistir do curso",
        "I give up, this is too hard",
    ],
)
def test_frustration_goes_to_welcome_before_correction(message: str) -> None:
    result = route(message)
    assert result.agent == "welcome"
    assert result.frustration


def test_frustration_wins_over_exercise_request() -> None:
    assert route("Não consigo fazer o exercício, sou muito burra").agent == "welcome"


@pytest.mark.parametrize(
    ("message", "intent"),
    [
        ("Quero apagar meus dados", "delete_data"),
        ("Pode me ajudar com meu currículo?", "cv"),
        ("Como se diz 'cuenta' em português?", "question"),
        ("Ontem eu fui no mercado", "practice"),
    ],
)
def test_intents(message: str, intent: str) -> None:
    assert route(message).intent == intent


def test_language_from_message_when_profile_unknown() -> None:
    assert detect_language("Mwen vle aprann pale pòtigè pou travay nan restoran") == "ht"
    assert detect_language("ok") == "pt"
    assert detect_language("hola", "es") == "es"
