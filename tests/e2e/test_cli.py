"""CLI end to end with a scripted LLM (spec 1.5, Phase 2 evidence)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fakes import scripted_llm
from linguabit.career.parser import parse_resume_file
from linguabit.cli import main

ANALYSIS: dict[str, Any] = {
    "strengths": [{"text": "Atendimento a clientes", "evidence_ids": ["ev-002"]}],
    "gaps": [],
    "suggested_reframes": [{"reframe_id": "RQ01", "evidence_ids": ["ev-001"]}],
    "off_catalog_evidence_ids": [],
    "questions": ["Mais ou menos quantos pedidos por semana?"],
}
WRITER: dict[str, Any] = {
    "lines": [
        {
            "section": "experiencia",
            "text": "Produção e venda de arepas por encomenda",
            "evidence_ids": ["ev-001"],
            "reframe_id": "RQ01",
        },
        {
            "section": "habilidades",
            "text": "Atendimento a clientes pelo WhatsApp",
            "evidence_ids": ["ev-002"],
            "reframe_id": None,
        },
        {"section": "experiencia", "text": "Gerente de vendas", "evidence_ids": ["ev-001"]},
    ]
}


def run_cli(argv: list[str], answers: dict[str, Any], inputs: list[str] | None = None):  # type: ignore[no-untyped-def]
    llm, client = scripted_llm(answers)
    told: list[str] = []
    feed = iter(inputs or [])

    def ask(_q: str) -> str:
        try:
            return next(feed)
        except StopIteration as exc:
            raise EOFError from exc

    code = main(argv, llm=llm, ask=ask, tell=told.append)
    return code, "\n".join(told), client


def test_cv_from_file_writes_docx_and_txt_that_read_back(tmp_path: Path) -> None:
    cv_file = tmp_path / "cv.txt"
    cv_file.write_text(
        "Mariela Rondón\nmariela.rondon@example.com\n\n"
        "Vendo arepas por encomenda.\nAtendo clientes pelo WhatsApp.\n",
        encoding="utf-8",
    )
    job = tmp_path / "vaga.txt"
    job.write_text("Atendente de loja. Atendimento ao público. Sistema de caixa.", encoding="utf-8")
    out = tmp_path / "out"

    code, told, client = run_cli(
        ["cv", "--input", str(cv_file), "--job", str(job), "--out", str(out)],
        {"recruiter_analyst": ANALYSIS, "resume_writer": WRITER},
    )

    assert code == 0
    assert "Gerente de vendas  [inflated_title]" in told  # blocked and shown, never silent
    assert "[lacuna] Sistema de caixa" in told
    assert "Mariela" not in " ".join(client.sent("recruiter_analyst"))
    parsed = parse_resume_file(out / "curriculo.docx")
    assert parsed.sections["geral"][0] == "Mariela Rondón"
    assert parsed.sections["experiencia"] == ["Produção e venda de arepas por encomenda"]
    assert "Gerente" not in parsed.raw_text
    assert (out / "curriculo.txt").read_text(encoding="utf-8").startswith("Mariela Rondón")


def test_cv_interview_needs_confirmation(tmp_path: Path) -> None:
    answers = [
        "Atendimento",
        "Vendo arepas por encomenda",
        "Manaus, 4 anos",
        "Faço e vendo",
        "Entreguei uma festa no prazo",
        "Caderno",
        "n",
        "Técnica em Administração",
        "Espanhol",
    ]
    code, _, client = run_cli(
        ["cv", "--interview", "--out", str(tmp_path)],
        {"recruiter_analyst": ANALYSIS, "resume_writer": WRITER},
        [*answers, "n"],
    )
    assert code == 1 and client.requests == []  # nothing analyzed without confirmation (R3)
    assert not (tmp_path / "curriculo.docx").exists()

    code, _, client = run_cli(
        ["cv", "--interview", "--out", str(tmp_path)],
        {"recruiter_analyst": ANALYSIS, "resume_writer": WRITER},
        [*answers, "s"],
    )
    assert code == 0 and (tmp_path / "curriculo.docx").exists()


def test_chat_routes_frustration_to_welcome_before_correction() -> None:
    answers = {
        "welcome": {
            "reply": "Calma, você está indo bem.",
            "asks_to_continue": True,
            "next_step": "Respirar",
        },
        "correction": {
            "acknowledgement": "Ontem eu fui: perfeito.",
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
            "next_step": "Repita la frase",
            "extra_error_categories": [],
        },
    }
    code, told, client = run_cli(
        ["chat", "--lang", "es"],
        answers,
        ["no consigo, nunca vou falar bem", "Ontem eu fui no mercado e comprei el leite", "sair"],
    )
    assert code == 0
    assert [r.task for r in client.requests] == ["welcome", "correction"]
    assert "Calma, você está indo bem." in told
    assert "el leite → o leite" in told


def test_chat_failure_is_never_silent() -> None:
    bad = {"correction": {"unexpected": True}}
    _, told, _ = run_cli(["chat"], bad, ["Eu tem trinta anos"])
    assert "Guardei sua mensagem" in told
