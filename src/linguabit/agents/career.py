"""Career agents (Phase 2): recruiter_analyst and resume_writer.

Both read the person's account, so they get no tools (R6). Their output is checked in code by the
pipeline: evidence ids must exist, reframes must be in the catalog and every resume line goes
through the fidelity validator (R2). They may mention fields such as "agente de saúde", so the
generic sensitive-output block is off and replaced by narrower checks.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from linguabit.agents.base import AgentSpec, mentions_sensitive

Section = Literal["objetivo", "experiencia", "formacao", "idiomas", "habilidades"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- recruiter_analyst -------------------------------------------------------------------
class AnalystInput(_Model):
    evidence: str = Field(description="Trechos do relato, um por linha: 'ev-001: texto'")
    catalog: str = Field(description="Catálogo de reenquadramentos: 'RQ01 | atividade | ...'")


class Strength(_Model):
    text: str = Field(description="Competência com as palavras da pessoa")
    evidence_ids: list[str]


class SuggestedReframe(_Model):
    reframe_id: str = Field(description="Id do catálogo, por exemplo RQ01")
    evidence_ids: list[str]


class AnalysisReport(_Model):
    strengths: list[Strength]
    gaps: list[str] = Field(description="Informações que faltam no relato, nunca lacunas de tempo")
    suggested_reframes: list[SuggestedReframe]
    off_catalog_evidence_ids: list[str] = Field(
        description="Atividades relatadas sem par no catálogo: vão para revisão humana"
    )
    questions: list[str] = Field(description="Perguntas curtas para a pessoa, no máximo 3")


def _check_analysis(_payload: AnalystInput, output: AnalysisReport) -> list[str]:
    asked = [*output.gaps, *output.questions]
    issues = ["sensitive_question"] if any(mentions_sensitive(q) for q in asked) else []
    if len(output.questions) > 3:
        issues.append("too_many_questions")
    return issues


RECRUITER_ANALYST = AgentSpec(
    name="recruiter_analyst",
    input_model=AnalystInput,
    output_model=AnalysisReport,
    external_fields=("evidence",),
    block_sensitive_output=False,
    quality_check=_check_analysis,
)


# --- resume_writer -----------------------------------------------------------------------
class WriterInput(_Model):
    evidence: str
    analysis: str = Field(description="AnalysisReport em JSON")
    reframes: str = Field(description="Pares do catálogo sugeridos, com limites")
    language: Literal["pt", "en"] = "pt"


class WriterLine(_Model):
    section: Section
    text: str
    evidence_ids: list[str]
    reframe_id: str | None = None


class WriterOutput(_Model):
    lines: list[WriterLine]


RESUME_WRITER = AgentSpec(
    name="resume_writer",
    input_model=WriterInput,
    output_model=WriterOutput,
    external_fields=("evidence",),
    block_sensitive_output=False,
    quality_check=lambda _p, o: [] if o.lines else ["empty_resume"],
)
