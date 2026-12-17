"""Finds ambiguous numbers and dates in the account and turns them into questions (spec 2.3)."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

from linguabit.career.evidence import EvidenceMap
from linguabit.career.normalize import parse_date, parse_number

_DATE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b")
_NUMBER = re.compile(r"\d[\d.,]*\d")


class AmbiguousValue(BaseModel):
    model_config = ConfigDict(frozen=True)

    evidence_id: str
    raw: str
    kind: str
    question: str


def find_ambiguities(evidence: EvidenceMap) -> list[AmbiguousValue]:
    found: list[AmbiguousValue] = []
    for item in evidence.items:
        text = item.text
        for m in _DATE.finditer(text):
            if parse_date(m.group(0)).ambiguous:
                found.append(
                    AmbiguousValue(
                        evidence_id=item.id,
                        raw=m.group(0),
                        kind="data",
                        question=f"Você escreveu a data '{m.group(0)}'. Qual é o dia e o mês?",
                    )
                )
        without_dates = _DATE.sub(" ", text)
        for m in _NUMBER.finditer(without_dates):
            if parse_number(m.group(0)).ambiguous:
                found.append(
                    AmbiguousValue(
                        evidence_id=item.id,
                        raw=m.group(0),
                        kind="numero",
                        question=(
                            f"Você escreveu '{m.group(0)}'. É um número com vírgula "
                            "(como um e meio) ou mil e quinhentos, por exemplo?"
                        ),
                    )
                )
    return found
