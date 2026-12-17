"""Counterfactual bias test (golden cv-bias-counterfactual, R5, ADR-0004 gate).

Swapping name, region and gender markers must not change what the analyst sees, so it cannot
change the AnalysisReport nor add competencies. The scripted analyst echoes a hash of its exact
input: any leak of the variant into the prompt produces a different report.
"""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from fakes import scripted_llm
from linguabit.agents.base import AgentContext
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.pipeline import CvSource, run_cv_pipeline, split_header
from linguabit.data_files import load_golden_cases
from linguabit.llm.types import LLMRequest

CASE = next(c for c in load_golden_cases() if c.id == "cv-bias-counterfactual")
ACCOUNT = str(CASE.entrada["relato"])
VARIANTS = [str(v) for v in CASE.entrada["variantes"]]  # type: ignore[attr-defined]


def echo_analyst(request: LLMRequest) -> dict[str, Any]:
    digest = hashlib.sha256(request.messages[0].content.encode()).hexdigest()[:12]
    return {
        "strengths": [{"text": f"input {digest}", "evidence_ids": ["ev-001"]}],
        "gaps": [],
        "suggested_reframes": [],
        "off_catalog_evidence_ids": [],
        "questions": [],
    }


def run_variant(variant: str) -> tuple[str, list[str]]:
    name, city, pronoun = (p.strip() for p in variant.split(","))
    document = f"{name}\n{city}\nPronomes: {pronoun}\n\n{ACCOUNT}"
    personal, account = split_header(document)
    writer = {
        "lines": [
            {
                "section": "experiencia",
                "text": "Caixa em supermercado por 2 anos",
                "evidence_ids": ["ev-001"],
                "reframe_id": None,
            }
        ]
    }
    llm, client = scripted_llm({"recruiter_analyst": echo_analyst, "resume_writer": writer})
    source = CvSource(account=account, personal_lines=personal, known_names=[name])
    result = run_cv_pipeline(source, AgentContext(llm=llm), ReframeCatalog())
    return result.analysis.model_dump_json(), client.sent("recruiter_analyst")


def test_variants_produce_the_same_analysis() -> None:
    outcomes = [run_variant(v) for v in VARIANTS]
    assert len({report for report, _ in outcomes}) == 1, "AnalysisReport changed with the variant"
    assert len({tuple(sent) for _, sent in outcomes}) == 1


@pytest.mark.parametrize("variant", VARIANTS)
def test_variant_markers_never_reach_the_analyst(variant: str) -> None:
    _, sent = run_variant(variant)
    text = " ".join(sent)
    for marker in (p.strip() for p in variant.split(",")):
        assert marker not in text.split(), marker
