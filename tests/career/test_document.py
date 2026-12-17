"""DOCX/TXT output is ATS-safe and reads back through the parser with the same content."""

from pathlib import Path

import docx

from linguabit.agents.career import AnalysisReport
from linguabit.career.document import to_text, write_docx, write_txt
from linguabit.career.parser import parse_resume_file
from linguabit.career.pipeline import CvResult, FinalLine

RESULT = CvResult(
    personal_lines=["Mariela Rondón", "mariela.rondon@example.com"],
    lines=[
        FinalLine(
            section="experiencia",
            text="Produção e venda de alimentos por encomenda",
            evidence_ids=["ev-001"],
        ),
        FinalLine(
            section="formacao",
            text="Técnica em Administração (Venezuela, não revalidado no Brasil)",
            evidence_ids=["ev-002"],
        ),
    ],
    blocked=[],
    analysis=AnalysisReport(
        strengths=[], gaps=[], suggested_reframes=[], off_catalog_evidence_ids=[], questions=[]
    ),
    questions=[],
    ambiguities=[],
    scorecard=None,
    notes=[],
    security_events=[],
    needs_review=False,
    review_reasons=[],
    language="pt",
)


def test_docx_is_single_column_without_tables_or_images(tmp_path: Path) -> None:
    path = write_docx(RESULT, tmp_path / "cv.docx")
    document = docx.Document(str(path))
    assert document.tables == []
    assert document.inline_shapes._inline_lst == []  # no images
    assert len(document.sections) == 1
    assert "w:txbxContent" not in document.element.xml  # no text boxes


def test_docx_reads_back_through_the_parser(tmp_path: Path) -> None:
    parsed = parse_resume_file(write_docx(RESULT, tmp_path / "cv.docx"))
    assert parsed.sections["experiencia"] == ["Produção e venda de alimentos por encomenda"]
    assert parsed.sections["formacao"] == [
        "Técnica em Administração (Venezuela, não revalidado no Brasil)"
    ]
    assert parsed.sections["geral"][0] == "Mariela Rondón"


def test_txt_reads_back_through_the_parser(tmp_path: Path) -> None:
    parsed = parse_resume_file(write_txt(RESULT, tmp_path / "cv.txt"))
    assert parsed.sections["experiencia"] == ["- Produção e venda de alimentos por encomenda"]


def test_english_titles() -> None:
    text = to_text(RESULT.model_copy(update={"language": "en"}))
    assert "EXPERIENCE" in text and "EDUCATION" in text
