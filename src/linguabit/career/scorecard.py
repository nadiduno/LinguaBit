"""Scorecard: compares a pasted job posting with the person's evidence (R2, R5, R9).

Lexical and deterministic: each requirement is matched to evidence fragments by shared word
stems. Requirements that mention protected attributes are ignored, never scored.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from linguabit.career.evidence import EvidenceMap
from linguabit.career.text import fold, keywords
from linguabit.safety.injection import REMOVED
from linguabit.safety.pii import SENSITIVE_TERMS

Status = Literal["atende", "parcial", "lacuna", "ignorado"]

# Requirements about these are discriminatory or irrelevant to the person's ability (R5).
_PROTECTED = (
    *SENSITIVE_TERMS,
    "idade",
    "anos de idade",
    "nacionalidade",
    "brasileir",
    "boa aparencia",
    "sexo",
    "genero",
    "estado civil",
    "filhos",
    "foto",
)
_SPLIT = re.compile(r"[.;\n]|,(?=\s)")


class MatchItem(BaseModel):
    requirement: str
    status: Status
    evidence_ids: list[str] = Field(default_factory=list)


class Scorecard(BaseModel):
    items: list[MatchItem]
    strengths: list[str]
    gaps: list[str]
    next_step: str


def _requirements(job_text: str) -> list[str]:
    # A sanitized injection ("[instrução removida]") is not a requirement of the job.
    parts = [p.replace(REMOVED, "").strip(" -•\t") for p in _SPLIT.split(job_text)]
    return [p for p in parts if len(keywords(p)) >= 1]


def build(job_text: str, evidence: EvidenceMap) -> Scorecard:
    items: list[MatchItem] = []
    for req in _requirements(job_text):
        folded = fold(req)
        if any(fold(term) in folded for term in _PROTECTED):
            items.append(MatchItem(requirement=req, status="ignorado"))
            continue
        req_kw = keywords(req)
        matches = [ev for ev in evidence.items if req_kw & keywords(ev.text)]
        if not matches:
            status: Status = "lacuna"
        else:
            covered = set().union(*(req_kw & keywords(ev.text) for ev in matches))
            status = "atende" if len(covered) * 2 >= len(req_kw) else "parcial"
        items.append(
            MatchItem(requirement=req, status=status, evidence_ids=[ev.id for ev in matches])
        )

    strengths = [i.requirement for i in items if i.status in ("atende", "parcial")]
    gaps = [i.requirement for i in items if i.status == "lacuna"]
    if gaps:
        next_step = f"Próximo passo: vamos conversar sobre '{gaps[0]}'. Você já fez algo parecido?"
    else:
        next_step = "Próximo passo: vamos treinar a entrevista para essa vaga."
    return Scorecard(items=items, strengths=strengths, gaps=gaps, next_step=next_step)
