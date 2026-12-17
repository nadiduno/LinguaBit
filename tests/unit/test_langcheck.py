"""Language guess and correction quality check, from the 2026-12-16 live run (qwen3:4b)."""

import pytest

from linguabit.agents.langcheck import guess_language
from linguabit.agents.language import (
    Correction,
    CorrectionInput,
    CorrectionOutput,
    _check_correction,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Em português do Brasil, usamos 'eu' para 'I' (eu).", "pt"),
        ("o 'el' é pra 'o' no português", "pt"),
        ("En portugués se dice 'leite', sin el artículo 'el'.", "es"),
        ("El verbo cambia con la persona: decimos 'eu tenho'.", "es"),
        ("On dit 'je travaille' avec le verbe au présent.", "fr"),
        ("We say 'technical support' in English, it is the usual word.", "en"),
        ("Nou di 'Eu trabalho' paske se mwen ki fè aksyon an.", "ht"),
        ("نقول 'Eu tenho' لأن الفعل يتغير مع الشخص", "ar"),
        ("ok", None),
        ("", None),
    ],
)
def test_guess_language(text: str, expected: str | None) -> None:
    assert guess_language(text) == expected


def correction(
    lang: str, explanation: str, fallback: bool = False, ack: str = "Ontem eu fui"
) -> CorrectionOutput:
    return CorrectionOutput.model_validate(
        {
            "acknowledgement": ack,
            "corrections": [
                Correction(
                    original="el leite",
                    suggestion="o leite",
                    explanation=explanation,
                    category="artigo",
                )
            ],
            "explanation_language": lang,
            "used_fallback_language": fallback,
            "next_step": "Repita a frase",
            "extra_error_categories": [],
        }
    )


ES = CorrectionInput(message="x", native_language="es")
AR = CorrectionInput(message="x", native_language="ar")


def test_declared_spanish_but_written_in_portuguese_is_rejected() -> None:
    out = correction("es", "o 'el' é pra 'o' no português")
    assert "explanation_language_mismatch" in _check_correction(ES, out)


def test_real_spanish_explanation_passes() -> None:
    out = correction("es", "En portugués se dice 'o leite', con el artículo 'o'.")
    assert _check_correction(ES, out) == []


def test_portuguese_without_fallback_flag_is_rejected() -> None:
    out = correction("pt", "É a forma correta de dizer em português", fallback=False)
    assert "fallback_not_flagged" in _check_correction(AR, out)


def test_flagged_portuguese_fallback_passes() -> None:
    out = correction("pt", "É a forma correta de dizer em português", fallback=True)
    assert _check_correction(AR, out) == []


def test_explanation_in_a_third_language_is_rejected() -> None:
    out = correction("es", "En portugués se dice 'o leite', con el artículo 'o'.")
    assert "explanation_not_native" in _check_correction(AR, out)


def test_empty_answer_is_rejected() -> None:
    out = correction("es", "En portugués se dice 'o leite', con el artículo 'o'.", ack="")
    assert "empty_field" in _check_correction(ES, out)


def test_quoted_citations_do_not_count_as_the_explanation_language() -> None:
    from linguabit.agents.langcheck import strip_quoted

    spanish = "Casi, vamos a ajustar: cuando vamos a algún lugar, usamos 'ao' en vez de 'no'."
    assert guess_language(strip_quoted(spanish)) != "pt"
    portuguese = 'Casi, vamos a ajustar: em português usamos "o" em vez de "el".'
    assert guess_language(strip_quoted(portuguese)) == "pt"
    assert strip_quoted("on dit l'école") == "on dit l'école"
