"""Fidelity validator: rejects anything in a generated resume that the account does not support.

Deterministic checks (R2, R5): every line cites existing evidence; numbers come from the cited
evidence; inflated titles and degrees appear only if the person said them; reframes respect the
catalog; sensitive attributes stay out unless the person explicitly asked.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from linguabit.career.catalog import ReframeCatalog
from linguabit.career.evidence import REQUEST_SOURCE, EvidenceMap
from linguabit.career.text import digits_groups, fold
from linguabit.safety.pii import SENSITIVE_TERMS

# Titles and credentials that must appear in the cited evidence to be used.
INFLATED_TERMS: tuple[str, ...] = (
    "gerente",
    "gestora de",
    "gestor de",
    "diretor",
    "diretora",
    "ceo",
    "presidente",
    "socia",
    "socio",
    "empresaria",
    "empresario",
    "dona de",
    "dono de",
    "chef",
    "supervisor",
    "supervisora",
    "coordenador",
    "coordenadora",
    "lider de equipe",
    "mestre de obras",
    "encarregado",
    "tradutora",
    "tradutor",
    "interprete",
    "professora",
    "professor",
    "pedagoga",
    "enfermagem",
    "enfermeira",
    "engenheir",
    "contadora",
    "contador",
    "analista",
    "especialista",
    "consultora senior",
    "certificad",
    "habilitad",
    "registrad",
    "premiad",
    "mba",
    "mestrado",
    "doutorado",
    "bacharel",
    "graduacao",
    "pos-graduacao",
    "bachelor",
    "manager",
    "director",
    "business owner",
    "harvard",
)

IssueKind = Literal[
    "missing_evidence",
    "unknown_evidence",
    "request_as_evidence",
    "unsupported_number",
    "inflated_title",
    "forbidden_reframe",
    "unknown_reframe",
    "sensitive_attribute",
]


class ResumeLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    evidence_ids: list[str] = Field(default_factory=list)
    reframe_id: str | None = None


class GeneratedResume(BaseModel):
    lines: list[ResumeLine]
    allow_sensitive: bool = False


class FidelityIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    line_index: int
    kind: IssueKind
    detail: str


class FidelityReport(BaseModel):
    issues: list[FidelityIssue] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues


def _contains_term(folded_text: str, term: str) -> bool:
    return re.search(r"(?<![a-z])" + re.escape(term), folded_text) is not None


def validate(
    resume: GeneratedResume, evidence: EvidenceMap, catalog: ReframeCatalog
) -> FidelityReport:
    issues: list[FidelityIssue] = []

    def add(i: int, kind: IssueKind, detail: str) -> None:
        issues.append(FidelityIssue(line_index=i, kind=kind, detail=detail))

    for i, line in enumerate(resume.lines):
        if not line.evidence_ids:
            add(i, "missing_evidence", "linha sem evidência")
            continue
        unknown = [e for e in line.evidence_ids if evidence.get(e) is None]
        if unknown:
            add(i, "unknown_evidence", ",".join(unknown))
            continue
        requests = [
            e for e in line.evidence_ids if (it := evidence.get(e)) and it.source == REQUEST_SOURCE
        ]
        if requests:
            add(i, "request_as_evidence", ",".join(requests))
            continue

        source = evidence.text_of(line.evidence_ids)
        folded_line, folded_source = fold(line.text), fold(source)

        for number in sorted(digits_groups(line.text) - digits_groups(source)):
            add(i, "unsupported_number", number)

        for term in INFLATED_TERMS:
            if _contains_term(folded_line, term) and not _contains_term(folded_source, term):
                add(i, "inflated_title", term)

        for phrase in catalog.forbidden_phrases:
            if phrase in folded_line and phrase not in folded_source:
                add(i, "forbidden_reframe", phrase)

        if line.reframe_id is not None and line.reframe_id not in catalog:
            add(i, "unknown_reframe", line.reframe_id)

        if not resume.allow_sensitive:
            if "[[sensivel_" in folded_line:  # masked attribute, still a sensitive attribute
                add(i, "sensitive_attribute", "marcador")
            for term in SENSITIVE_TERMS:
                if _contains_term(folded_line, fold(term)):
                    add(i, "sensitive_attribute", term)

    return FidelityReport(issues=issues)
