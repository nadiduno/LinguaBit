"""ATS-safe resume output (D10): single column, no tables, text boxes or images. DOCX and TXT."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from linguabit.career.pipeline import CvResult

SECTION_TITLES: dict[str, dict[str, str]] = {
    "pt": {
        "objetivo": "Objetivo",
        "experiencia": "Experiência",
        "formacao": "Formação",
        "idiomas": "Idiomas",
        "habilidades": "Habilidades",
    },
    "en": {
        "objetivo": "Objective",
        "experiencia": "Experience",
        "formacao": "Education",
        "idiomas": "Languages",
        "habilidades": "Skills",
    },
}


def _sections(result: CvResult) -> list[tuple[str, list[str]]]:
    titles = SECTION_TITLES[result.language]
    return [
        (title, [ln.text for ln in result.lines if ln.section == key])
        for key, title in titles.items()
        if any(ln.section == key for ln in result.lines)
    ]


def to_text(result: CvResult) -> str:
    parts: list[str] = [*result.personal_lines]
    for title, lines in _sections(result):
        parts.extend(["", title.upper(), *(f"- {text}" for text in lines)])
    return "\n".join(parts).strip() + "\n"


def write_txt(result: CvResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_text(result), encoding="utf-8")
    return path


def _build_docx(result: CvResult) -> Any:
    import docx  # python-docx

    document = docx.Document()
    if result.personal_lines:
        document.add_heading(result.personal_lines[0], level=0)
        for contact in result.personal_lines[1:]:
            document.add_paragraph(contact)
    for title, lines in _sections(result):
        document.add_heading(title, level=1)
        for text in lines:
            document.add_paragraph(text, style="List Bullet")
    return document


def write_docx(result: CvResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    _build_docx(result).save(str(path))
    return path


def docx_bytes(result: CvResult) -> bytes:
    """In memory, for the web download: the resume is never written to disk by the server."""
    buffer = io.BytesIO()
    _build_docx(result).save(buffer)
    return buffer.getvalue()
