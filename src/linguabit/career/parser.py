"""Resume parser: PDF, DOCX or TXT -> text -> sections + Evidence Map.

Tables (DOCX tables or Markdown pipes) are flattened into one line per row with the header
names, so 'Função: Caixa' stays attached to its own period and place.
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

from linguabit.career.evidence import EvidenceMap
from linguabit.career.text import fold

SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "objetivo": ("objetivo", "objective", "perfil"),
    "experiencia": ("experiencia", "experiencias", "experience", "historico profissional"),
    "formacao": ("formacao", "educacao", "escolaridade", "education", "estudos", "cursos"),
    "idiomas": ("idiomas", "linguas", "languages"),
    "habilidades": ("habilidades", "competencias", "skills"),
}
SUPPORTED_SUFFIXES = (".txt", ".docx", ".pdf")


class UnsupportedFormatError(ValueError):
    pass


class ParsedResume(BaseModel):
    raw_text: str
    sections: dict[str, list[str]] = Field(default_factory=dict)
    evidence: EvidenceMap


def _docx_text(path: Path) -> str:
    import docx  # python-docx

    document = docx.Document(str(path))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        lines.extend(_rows_to_lines(rows))
    return "\n".join(lines)


def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8")
    if suffix == ".docx":
        return _docx_text(path)
    if suffix == ".pdf":
        return _pdf_text(path)
    raise UnsupportedFormatError(suffix)


def _rows_to_lines(rows: list[list[str]]) -> list[str]:
    if len(rows) < 2:
        return [" ".join(r) for r in rows]
    header, *body = rows
    return [
        "; ".join(f"{h}: {v}" for h, v in zip(header, row, strict=False) if v) + "." for row in body
    ]


_PIPE_ROW = re.compile(r"^\s*\|(.+)\|\s*$")
_PIPE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}")


def _flatten_markdown_tables(text: str) -> str:
    out: list[str] = []
    table: list[list[str]] = []
    for line in [*text.splitlines(), ""]:
        if m := _PIPE_ROW.match(line):
            if not _PIPE_SEP.match(line):
                table.append([c.strip() for c in m.group(1).split("|")])
            continue
        if table:
            out.extend(_rows_to_lines(table))
            table = []
        out.append(line)
    return "\n".join(out).rstrip("\n")


def _section_of(line: str) -> str | None:
    key = fold(line).strip(" :#*-")
    for section, aliases in SECTION_ALIASES.items():
        if key in aliases:
            return section
    return None


def parse_resume_text(text: str) -> ParsedResume:
    flat = _flatten_markdown_tables(text)
    sections: dict[str, list[str]] = {}
    current = "geral"
    for line in flat.splitlines():
        if not line.strip():
            continue
        if (section := _section_of(line)) is not None:
            current = section
            continue
        sections.setdefault(current, []).append(line.strip())
    return ParsedResume(
        raw_text=text, sections=sections, evidence=EvidenceMap.from_text(flat, source="curriculo")
    )


def parse_resume_file(path: Path) -> ParsedResume:
    return parse_resume_text(extract_text(path))
