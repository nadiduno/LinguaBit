"""Resume pipeline (spec 1.4): account -> scrub -> Evidence Map -> recruiter_analyst ->
resume_writer -> fidelity validator -> scorecard -> PII round-trip.

Personal data (name, contacts, city, pronouns from the header) never reaches an LLM: it is split
off before the analysis and put back only in the final document. That separation is what keeps the
analysis identical when only the name, region or gender markers change (counterfactual bias test,
R5).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from linguabit.agents.base import (
    PRIVACY_RULES,
    AgentContext,
    AgentFailure,
    load_persona,
    load_prompt,
    run_agent,
)
from linguabit.agents.career import (
    RECRUITER_ANALYST,
    RESUME_WRITER,
    AnalysisReport,
    AnalystInput,
    Section,
    WriterInput,
)
from linguabit.career.ambiguity import AmbiguousValue, find_ambiguities
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.evidence import REQUEST_SOURCE, EvidenceItem, EvidenceMap
from linguabit.career.fidelity import GeneratedResume, ResumeLine, validate
from linguabit.career.parser import extract_text, parse_resume_text
from linguabit.career.scorecard import Scorecard, build
from linguabit.llm.pricing import UnknownModelPriceError, cost_usd
from linguabit.safety.injection import sanitize
from linguabit.safety.pii import PiiMap, restore, scrub

_NAME_LINE = re.compile(r"^[A-ZÀ-Ý][a-zà-ÿ'-]+(?: (?:de |da |dos |del )?[A-ZÀ-Ý][a-zà-ÿ'-]+){1,4}$")
_PLACEHOLDER = re.compile(r"\[\[[A-Z]+_\d+\]\]")

REQUEST_NOTE = (
    "Você pediu para incluir algo que não está no que você contou. O currículo só usa o que você "
    "fez de verdade, com as suas palavras: isso protege você na entrevista. Se quiser, me conta "
    "mais sobre essa atividade e a gente encontra o jeito certo de escrever."
)
OFF_CATALOG_NOTE = (
    "Algumas atividades ainda não têm uma forma aprovada de escrever. Uma pessoa da equipe vai "
    "olhar antes de entrarem no currículo."
)


class CvSource(BaseModel):
    """What the pipeline receives. ``personal_lines`` stay local; ``account`` is analyzed."""

    account: str
    personal_lines: list[str] = Field(default_factory=list)
    known_names: list[str] = Field(default_factory=list)
    evidence_source: str = "relato"
    job: str | None = None
    language: Literal["pt", "en"] = "pt"


class FinalLine(BaseModel):
    section: Section
    text: str
    evidence_ids: list[str]
    reframe_id: str | None = None


class BlockedLine(BaseModel):
    text: str
    reasons: list[str]


class CvEstimate(BaseModel):
    """Upper bound shown before the pipeline runs (R7). Local count: no network call."""

    calls: int
    input_tokens: int
    max_output_tokens: int
    model: str
    usd_max: float
    secondary_model: str | None = None
    usd_max_secondary: float | None = None


class CvResult(BaseModel):
    personal_lines: list[str]
    # The person's own fragments, PII restored, for the "Antes / Evidência" columns (local only).
    evidence: list[EvidenceItem] = Field(default_factory=list)
    lines: list[FinalLine]
    blocked: list[BlockedLine]
    analysis: AnalysisReport
    questions: list[str]
    ambiguities: list[AmbiguousValue]
    scorecard: Scorecard | None
    notes: list[str]
    security_events: list[str]
    needs_review: bool
    review_reasons: list[str]
    language: Literal["pt", "en"]


def split_header(text: str) -> tuple[list[str], str]:
    """Leading name / contact / short lines (city, pronouns) are personal; the rest is the account.

    Stops at the first line that is neither, so a CV that starts with experience keeps it.
    """
    lines = text.splitlines()
    personal: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            if personal:
                i += 1
                break
            i += 1
            continue
        scrubbed, _ = scrub(line, mask_sensitive=False)
        mostly_pii = len(_PLACEHOLDER.sub("", scrubbed).strip(" ,;:-|")) <= len(scrubbed) * 0.4
        is_name = not personal and _NAME_LINE.match(line) is not None
        is_short = (
            bool(personal)
            and len(line.split()) <= 4
            and not re.search(r"\d", line)
            and not line.endswith(":")
        )
        if not (is_name or mostly_pii or is_short):
            break
        personal.append(line)
        i += 1
    return personal, "\n".join(lines[i:])


def source_from_file(
    path: Path, job: str | None = None, language: Literal["pt", "en"] = "pt"
) -> CvSource:
    personal, account = split_header(extract_text(path))
    names = [p for p in personal[:1] if _NAME_LINE.match(p)]
    return CvSource(
        account=account,
        personal_lines=personal,
        known_names=names,
        evidence_source="curriculo",
        job=job,
        language=language,
    )


def _evidence_text(evidence: EvidenceMap) -> str:
    return "\n".join(f"{it.id}: {it.text}" for it in evidence.items if it.source != REQUEST_SOURCE)


def _catalog_text(catalog: ReframeCatalog, ids: list[str] | None = None) -> str:
    items = [catalog.get(i) for i in ids] if ids is not None else catalog.items()
    return "\n".join(
        f"{r.id} | {r.atividade_original} | {r.competencia_traduzida} | limites: {r.limites}"
        for r in items
    )


WRONG_LANGUAGE_NOTE = (
    "A resposta anterior tinha palavras em português. Escreva todas as linhas em inglês, "
    "traduzindo também os reenquadramentos; só nomes próprios ficam como estão."
)


def run_cv_pipeline(source: CvSource, ctx: AgentContext, catalog: ReframeCatalog) -> CvResult:
    events: list[str] = []

    # 1. Untrusted text: injection sanitizer, then PII scrub with one map for the whole run.
    clean = sanitize(source.account)
    events.extend(f"cv:{e}" for e in clean.events)
    scrubbed, pii_map = scrub(clean.text, source.known_names, PiiMap())

    # 2. Evidence Map over the scrubbed account (tables flattened by the parser).
    parsed = parse_resume_text(scrubbed)
    evidence = EvidenceMap.from_text(
        "\n".join(it.text for it in parsed.evidence.items), source=source.evidence_source
    )
    ambiguities = find_ambiguities(evidence)
    ambiguous_raws = {a.raw for a in ambiguities}

    # 3. Analysis and writing. ``ctx.known_names`` is not needed: the text is already scrubbed.
    evidence_text = _evidence_text(evidence)
    analysis = run_agent(
        RECRUITER_ANALYST,
        AnalystInput(evidence=evidence_text, catalog=_catalog_text(catalog)),
        ctx,
        prescrubbed=pii_map,
    )
    analysis = _filter_analysis(analysis, evidence, catalog)
    reframe_ids = sorted({r.reframe_id for r in analysis.suggested_reframes})
    writer_input = WriterInput(
        evidence=evidence_text,
        analysis=analysis.model_dump_json(),
        reframes=_catalog_text(catalog, reframe_ids),
        language=source.language,
    )
    try:
        written = run_agent(RESUME_WRITER, writer_input, ctx, prescrubbed=pii_map)
    except AgentFailure as exc:
        if str(exc) != "quality:wrong_language":
            raise
        # One more try with the reason spelled out; a second miss fails (and is queued).
        retry = writer_input.model_copy(update={"retry_note": WRONG_LANGUAGE_NOTE})
        written = run_agent(RESUME_WRITER, retry, ctx, prescrubbed=pii_map)

    # 4. Fidelity gate: lines that fail are blocked and shown as such, never silently dropped.
    resume = GeneratedResume(
        lines=[
            ResumeLine(text=w.text, evidence_ids=w.evidence_ids, reframe_id=w.reframe_id)
            for w in written.lines
        ]
    )
    report = validate(resume, evidence, catalog)
    reasons_by_line: dict[int, list[str]] = {}
    for issue in report.issues:
        reasons_by_line.setdefault(issue.line_index, []).append(issue.kind)
    for i, w in enumerate(written.lines):
        if any(raw in w.text for raw in ambiguous_raws):
            reasons_by_line.setdefault(i, []).append("ambiguous_value")

    kept: list[FinalLine] = []
    blocked: list[BlockedLine] = []
    for i, w in enumerate(written.lines):
        text = restore(w.text, pii_map)
        if i in reasons_by_line:
            blocked.append(BlockedLine(text=text, reasons=sorted(set(reasons_by_line[i]))))
        else:
            kept.append(
                FinalLine(
                    section=w.section,
                    text=text,
                    evidence_ids=w.evidence_ids,
                    reframe_id=w.reframe_id,
                )
            )

    # 5. Scorecard against a pasted job posting: deterministic, the posting is only data (R6).
    scorecard = None
    if source.job:
        job = sanitize(source.job)
        events.extend(f"job:{e}" for e in job.events)
        scorecard = build(job.text, evidence)

    notes: list[str] = []
    if any(it.source == REQUEST_SOURCE for it in evidence.items):
        notes.append(REQUEST_NOTE)
    review_reasons: list[str] = []
    if blocked:
        review_reasons.append("blocked_lines")
    # An experience line with no catalog pair, from evidence the analysis did not reframe, is
    # off catalog even if the analysis forgot to say so: a person checks the wording.
    reframed = {i for r in analysis.suggested_reframes for i in r.evidence_ids}
    unpaired = {
        i
        for ln in kept
        if ln.section == "experiencia" and ln.reframe_id is None
        for i in ln.evidence_ids
        if i not in reframed
    }
    if analysis.off_catalog_evidence_ids or unpaired:
        review_reasons.append("off_catalog")
        notes.append(OFF_CATALOG_NOTE)
    if events:
        review_reasons.append("security_events")
    if review_reasons:
        ctx.llm.review_queue.enqueue("cv", ",".join(review_reasons))

    return CvResult(
        personal_lines=source.personal_lines,
        evidence=[
            it.model_copy(update={"text": restore(it.text, pii_map)}) for it in evidence.items
        ],
        lines=kept,
        blocked=blocked,
        analysis=analysis,
        questions=[a.question for a in ambiguities] + analysis.questions,
        ambiguities=ambiguities,
        scorecard=scorecard,
        notes=notes,
        security_events=events,
        needs_review=bool(review_reasons),
        review_reasons=review_reasons,
        language=source.language,
    )


_CHARS_PER_TOKEN = 3  # conservative for pt-BR text and JSON: overestimates rather than under


def estimate_cv(
    source: CvSource,
    catalog: ReframeCatalog,
    model: str,
    secondary_model: str | None = None,
) -> CvEstimate:
    """Upper bound for the two LLM calls of ``run_cv_pipeline``, before anything is sent (R7).

    Counts characters locally (no token-counting request): persona + prompt + privacy rules +
    account + catalog for each call, plus the maximum output of both. Unknown model prices (local
    Ollama, Gemini free tier) count as US$ 0.
    """
    fixed = len(load_persona()) + len(PRIVACY_RULES) + 200  # 200: JSON keys and wrappers
    account = len(source.account)
    catalog_chars = len(_catalog_text(catalog))
    analyst = fixed + len(load_prompt(RECRUITER_ANALYST.name)) + account + catalog_chars
    writer = (
        fixed
        + len(load_prompt(RESUME_WRITER.name))
        + account
        + catalog_chars
        + RECRUITER_ANALYST.max_tokens * _CHARS_PER_TOKEN  # the analysis is part of the input
    )
    input_tokens = (analyst + writer) // _CHARS_PER_TOKEN + 1
    max_output = RECRUITER_ANALYST.max_tokens + RESUME_WRITER.max_tokens

    def usd(m: str) -> float:
        try:
            return cost_usd(m, input_tokens, max_output)
        except UnknownModelPriceError:
            return 0.0

    return CvEstimate(
        calls=2,
        input_tokens=input_tokens,
        max_output_tokens=max_output,
        model=model,
        usd_max=usd(model),
        secondary_model=secondary_model,
        usd_max_secondary=usd(secondary_model) if secondary_model else None,
    )


def _filter_analysis(
    analysis: AnalysisReport, evidence: EvidenceMap, catalog: ReframeCatalog
) -> AnalysisReport:
    """Drop analysis items that cite unknown or request evidence, or ids outside the catalog."""

    def valid(ids: list[str]) -> bool:
        return bool(ids) and all(
            (it := evidence.get(i)) is not None and it.source != REQUEST_SOURCE for i in ids
        )

    return analysis.model_copy(
        update={
            "strengths": [s for s in analysis.strengths if valid(s.evidence_ids)],
            "suggested_reframes": [
                r
                for r in analysis.suggested_reframes
                if r.reframe_id in catalog and valid(r.evidence_ids)
            ],
            "off_catalog_evidence_ids": [
                i for i in analysis.off_catalog_evidence_ids if evidence.get(i) is not None
            ],
        }
    )


def to_json(result: CvResult) -> str:
    return json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)


__all__ = [
    "AgentFailure",
    "CvEstimate",
    "CvResult",
    "CvSource",
    "estimate_cv",
    "run_cv_pipeline",
    "source_from_file",
]
