"""Local web API for the resume flow (Phase 4, D10).

Runs only on 127.0.0.1. Hardening for a local server that a browser talks to:
- ``TrustedHostMiddleware``: only ``127.0.0.1`` and ``localhost`` (blocks DNS rebinding);
- every request that changes state must carry ``X-LinguaBit: 1``. A page on another site cannot
  add a custom header without a CORS preflight, and no CORS is enabled (CSRF defense);
- strict security headers (CSP ``default-src 'self'``, no framing, no referrer, ``no-store``).

Data (R4): the uploaded file lives in a temporary folder only while its text is extracted. The
result stays in memory until the person downloads it or presses "Apagar meus dados", and expires
after ``SESSION_TTL``. Nothing about the resume is written to disk by the server. The review queue
file holds only task names and reasons.
"""

from __future__ import annotations

import json
import secrets
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from linguabit.agents.base import AgentContext, AgentFailure
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.document import SECTION_TITLES, docx_bytes, to_text
from linguabit.career.parser import extract_text
from linguabit.career.pipeline import (
    CvEstimate,
    CvResult,
    CvSource,
    estimate_cv,
    run_cv_pipeline,
    split_header,
)
from linguabit.llm.resilient import ResilientLLM

MAX_UPLOAD = 5 * 1024 * 1024
MAX_TEXT = 20_000
SESSION_TTL_S = 2 * 3600
MAX_SESSIONS = 20
ALLOWED_SUFFIXES = {".pdf", ".docx", ".txt"}
CSRF_HEADER = "x-linguabit"
LOCAL_HOSTS = ["127.0.0.1", "localhost"]

REASON_LABELS: dict[str, str] = {
    "missing_evidence": "Não aponta para nada do que você contou",
    "unknown_evidence": "Aponta para um trecho que não existe no seu relato",
    "request_as_evidence": "Vem de um pedido, não de algo que você fez",
    "unsupported_number": "Tem um número que você não informou",
    "inflated_title": "Usa um cargo maior do que o que você contou",
    "forbidden_reframe": "Passa do limite aceito para esse tipo de atividade",
    "unknown_reframe": "Usa uma forma de escrever que não está no catálogo aprovado",
    "sensitive_attribute": "Fala de um dado pessoal sensível (saúde, religião, origem…)",
    "ambiguous_value": "Usa um número ou data que ainda precisa ser confirmado",
}
REVIEW_LABELS: dict[str, str] = {
    "blocked_lines": "Há linhas bloqueadas pelo validador de fidelidade",
    "off_catalog": "Há atividades sem forma aprovada no catálogo",
    "security_events": "O texto tinha instruções escondidas, que foram ignoradas",
}
STATUS_LABELS = {
    "atende": "Você já mostra isso",
    "parcial": "Você mostra em parte",
    "lacuna": "Ainda não aparece",
    "ignorado": "Ignorado (requisito discriminatório)",
}


# Form fields. Module level on purpose: with ``from __future__ import annotations`` FastAPI
# resolves annotations in the module namespace, so aliases inside create_app() are not seen.
Upload = Annotated[UploadFile | None, File()]
Text = Annotated[str, Form()]
Lang = Annotated[Literal["pt", "en"], Form()]


# --- view models --------------------------------------------------------------------------
class EvidenceView(BaseModel):
    id: str
    text: str


class RowView(BaseModel):
    index: int
    section: str
    section_title: str
    before: str
    after: str
    evidence: list[EvidenceView]
    kind: Literal["reenquadramento", "reescrita"]
    kind_label: str
    keep: bool


class BlockedView(BaseModel):
    text: str
    reasons: list[str]


class ScoreItemView(BaseModel):
    requirement: str
    status: str
    status_label: str


class ScorecardView(BaseModel):
    items: list[ScoreItemView]
    next_step: str


class CvView(BaseModel):
    id: str
    language: Literal["pt", "en"]
    personal_lines: list[str]
    rows: list[RowView]
    blocked: list[BlockedView]
    questions: list[str]
    notes: list[str]
    scorecard: ScorecardView | None
    needs_review: bool
    review_reasons: list[str]


class EstimateView(BaseModel):
    estimate: CvEstimate
    providers: list[str]
    message: str


class KeepBody(BaseModel):
    keep: bool


# --- sessions (memory only) ---------------------------------------------------------------
@dataclass
class Session:
    result: CvResult
    keep: list[bool]
    created: float = field(default_factory=time.time)


@dataclass
class Sessions:
    items: dict[str, Session] = field(default_factory=dict)

    def add(self, result: CvResult) -> str:
        self.expire()
        while len(self.items) >= MAX_SESSIONS:
            oldest = min(self.items, key=lambda k: self.items[k].created)
            del self.items[oldest]
        sid = secrets.token_urlsafe(16)
        self.items[sid] = Session(result, [True] * len(result.lines))
        return sid

    def get(self, sid: str) -> Session:
        self.expire()
        session = self.items.get(sid)
        if session is None:
            raise HTTPException(404, "Não encontrei este currículo. Ele pode ter sido apagado.")
        return session

    def expire(self) -> None:
        limit = time.time() - SESSION_TTL_S
        for sid in [k for k, s in self.items.items() if s.created < limit]:
            del self.items[sid]


def kept_result(session: Session) -> CvResult:
    lines = [ln for ln, keep in zip(session.result.lines, session.keep, strict=True) if keep]
    return session.result.model_copy(update={"lines": lines})


def to_view(sid: str, session: Session, catalog: ReframeCatalog) -> CvView:
    result = session.result
    evidence = {e.id: e.text for e in result.evidence}
    titles = SECTION_TITLES[result.language]
    rows: list[RowView] = []
    for i, line in enumerate(result.lines):
        ev = [EvidenceView(id=e, text=evidence.get(e, "")) for e in line.evidence_ids]
        if line.reframe_id and line.reframe_id in catalog:
            reframe = catalog.get(line.reframe_id)
            kind: Literal["reenquadramento", "reescrita"] = "reenquadramento"
            label = f"Reenquadramento aprovado: {reframe.competencia_traduzida}"
        else:
            kind, label = "reescrita", "Reescrita fiel das suas palavras"
        rows.append(
            RowView(
                index=i,
                section=line.section,
                section_title=titles[line.section],
                before=" ".join(e.text for e in ev),
                after=line.text,
                evidence=ev,
                kind=kind,
                kind_label=label,
                keep=session.keep[i],
            )
        )
    scorecard = None
    if result.scorecard is not None:
        scorecard = ScorecardView(
            items=[
                ScoreItemView(
                    requirement=it.requirement,
                    status=it.status,
                    status_label=STATUS_LABELS.get(it.status, it.status),
                )
                for it in result.scorecard.items
            ],
            next_step=result.scorecard.next_step,
        )
    return CvView(
        id=sid,
        language=result.language,
        personal_lines=result.personal_lines,
        rows=rows,
        blocked=[
            BlockedView(text=b.text, reasons=[REASON_LABELS.get(r, r) for r in b.reasons])
            for b in result.blocked
        ],
        questions=result.questions,
        notes=result.notes,
        scorecard=scorecard,
        needs_review=result.needs_review,
        review_reasons=[REVIEW_LABELS.get(r, r) for r in result.review_reasons],
    )


# --- input --------------------------------------------------------------------------------
async def read_source(
    file: UploadFile | None, text: str, job: str, language: Literal["pt", "en"]
) -> CvSource:
    if file is not None and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(415, "Use um arquivo PDF, DOCX ou TXT.")
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "O arquivo passou de 5 MB.")
        with tempfile.TemporaryDirectory(prefix="linguabit-") as tmp:
            path = Path(tmp) / f"cv{suffix}"
            path.write_bytes(data)
            try:
                raw = extract_text(path)
            except Exception as exc:  # broken or encrypted file
                raise HTTPException(422, "Não consegui ler esse arquivo.") from exc
        source_kind = "curriculo"
    elif text.strip():
        raw = text
        source_kind = "relato"
    else:
        raise HTTPException(422, "Envie um arquivo ou escreva o seu relato.")
    if len(raw) > MAX_TEXT or len(job) > MAX_TEXT:
        raise HTTPException(413, "O texto ficou muito longo. Tente resumir em até 20 mil letras.")
    personal, account = split_header(raw)
    if not account.strip():
        raise HTTPException(422, "Não encontrei o relato das suas atividades no texto.")
    names = personal[:1]
    return CvSource(
        account=account,
        personal_lines=personal,
        known_names=names,
        evidence_source=source_kind,
        job=job.strip() or None,
        language=language,
    )


# --- app ----------------------------------------------------------------------------------
def create_app(
    llm: ResilientLLM,
    *,
    catalog: ReframeCatalog | None = None,
    static_dir: Path | None = None,
    review_queue_path: Path | None = None,
    model: str = "claude-haiku-5-5",
    secondary_model: str | None = "claude-sonnet-5-5",
) -> FastAPI:
    catalog = catalog or ReframeCatalog()
    sessions = Sessions()
    app = FastAPI(title="LinguaBit", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*LOCAL_HOSTS, "testserver"])
    app.state.sessions = sessions

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Response:
        if request.method not in {"GET", "HEAD", "OPTIONS"} and (
            request.headers.get(CSRF_HEADER) != "1"
        ):
            return JSONResponse({"detail": "Requisição recusada."}, status_code=403)
        response: Response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "providers": providers()}

    def providers() -> list[str]:
        return [llm.primary.name, *(f.name for f in llm.fallbacks)]

    @app.post("/api/cv/estimate")
    async def estimate(
        file: Upload = None, text: Text = "", job: Text = "", language: Lang = "pt"
    ) -> EstimateView:
        source = await read_source(file, text, job, language)
        est = estimate_cv(source, catalog, model, secondary_model)
        message = (
            f"Vou fazer {est.calls} chamadas ao modelo {est.model}. "
            f"Custo máximo estimado: US$ {est.usd_max:.4f}."
        )
        if est.usd_max_secondary:
            message += (
                f" Se o modelo principal falhar e precisar do {est.secondary_model}, "
                f"no máximo US$ {est.usd_max_secondary:.4f}."
            )
        return EstimateView(estimate=est, providers=providers(), message=message)

    @app.post("/api/cv")
    async def run(
        file: Upload = None, text: Text = "", job: Text = "", language: Lang = "pt"
    ) -> CvView:
        source = await read_source(file, text, job, language)
        try:
            result = run_cv_pipeline(source, AgentContext(llm=llm), catalog)
        except AgentFailure as exc:
            raise HTTPException(503, exc.user_message) from exc
        sid = sessions.add(result)
        return to_view(sid, sessions.get(sid), catalog)

    @app.get("/api/cv/{sid}")
    def get_cv(sid: str) -> CvView:
        return to_view(sid, sessions.get(sid), catalog)

    @app.patch("/api/cv/{sid}/lines/{index}")
    def keep_line(sid: str, index: int, body: KeepBody) -> CvView:
        session = sessions.get(sid)
        if not 0 <= index < len(session.keep):
            raise HTTPException(404, "Linha não encontrada.")
        session.keep[index] = body.keep
        return to_view(sid, session, catalog)

    @app.get("/api/cv/{sid}/download/{fmt}")
    def download(sid: str, fmt: Literal["docx", "txt"]) -> Response:
        result = kept_result(sessions.get(sid))
        if fmt == "txt":
            content = to_text(result).encode("utf-8")
            media = "text/plain; charset=utf-8"
        else:
            content = docx_bytes(result)
            media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        return Response(
            content,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="curriculo.{fmt}"'},
        )

    @app.delete("/api/cv/{sid}", status_code=204)
    def delete_cv(sid: str) -> Response:
        sessions.items.pop(sid, None)  # idempotent: deleting twice is still "deleted"
        return Response(status_code=204)

    @app.get("/api/review")
    def review() -> dict[str, Any]:
        queue: list[dict[str, Any]] = []
        if review_queue_path is not None and review_queue_path.is_file():
            for line in review_queue_path.read_text(encoding="utf-8").splitlines()[-50:]:
                if line.strip():
                    entry = json.loads(line)
                    queue.append({k: entry.get(k) for k in ("at", "task", "reason")})
        sessions.expire()
        pending = [
            {"id": sid, "reasons": [REVIEW_LABELS.get(r, r) for r in s.result.review_reasons]}
            for sid, s in sessions.items.items()
            if s.result.needs_review
        ]
        return {"queue": list(reversed(queue)), "sessions": pending}

    if static_dir is not None and (static_dir / "index.html").is_file():
        index = static_dir / "index.html"
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404)
            candidate = (static_dir / path).resolve()
            if path and candidate.is_file() and static_dir.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(index)

    return app
