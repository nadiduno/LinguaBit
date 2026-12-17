"""Web API for the resume flow (Phase 4 local, Phase 5 demo on Vercel: ADR-0008).

Stateless: the server keeps nothing about a resume between requests. ``POST /api/cv`` returns the
view plus ``state``, the full result signed with HMAC. The browser keeps both, decides which lines
stay, and sends ``state`` back to download. A ``state`` changed in the browser is refused, so only
lines that passed the fidelity validator can reach the file (R2). "Apagar meus dados" clears the
browser: there is nothing on the server to delete (R4).

Hardening:
- ``TrustedHostMiddleware`` with configured hosts (``127.0.0.1``/``localhost`` by default; the
  Vercel domain in the demo): blocks DNS rebinding;
- every request that changes state must carry ``X-LinguaBit: 1``. A page on another site cannot
  add a custom header without a CORS preflight, and no CORS is enabled (CSRF defense);
- strict security headers (CSP ``default-src 'self'``, no framing, no referrer, ``no-store``).

Demo mode (``WebConfig.demo``): input is only a synthetic golden set case, never a file or free
text; LLM calls need the demo access code; a daily limit caps use per server instance.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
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
from linguabit.web.demo import demo_cases, demo_jobs

MAX_UPLOAD = 5 * 1024 * 1024
MAX_TEXT = 20_000
STATE_TTL_S = 2 * 3600
ALLOWED_SUFFIXES = {".pdf", ".docx", ".txt"}
CSRF_HEADER = "x-linguabit"
DEMO_CODE_HEADER = "x-demo-code"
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
DEMO_ONLY_CASES = "Na demonstração, escolha um dos exemplos fictícios. Não envie dados reais."
STALE_STATE = "Este resultado não vale mais. Monte o currículo de novo."


# Form fields. Module level on purpose: with ``from __future__ import annotations`` FastAPI
# resolves annotations in the module namespace, so aliases inside create_app() are not seen.
Upload = Annotated[UploadFile | None, File()]
Text = Annotated[str, Form()]
Lang = Annotated[Literal["pt", "en"], Form()]


# --- configuration ------------------------------------------------------------------------
@dataclass(frozen=True)
class DemoConfig:
    access_code: str
    daily_limit: int = 30


@dataclass(frozen=True)
class WebConfig:
    allowed_hosts: list[str] = field(default_factory=lambda: list(LOCAL_HOSTS))
    signing_key: bytes = field(default_factory=lambda: secrets.token_bytes(32))
    demo: DemoConfig | None = None

    @classmethod
    def demo_from_env(cls, env: Mapping[str, str]) -> WebConfig:
        """Demo settings (ADR-0008). Refuses to start with a missing or weak secret."""
        code = env.get("LINGUABIT_DEMO_CODE", "").strip()
        key = env.get("LINGUABIT_SIGNING_KEY", "").strip()
        hosts = [h.strip() for h in env.get("LINGUABIT_ALLOWED_HOSTS", "").split(",") if h.strip()]
        if len(code) < 8:
            raise ValueError("LINGUABIT_DEMO_CODE precisa ter pelo menos 8 caracteres.")
        if len(key) < 32:
            raise ValueError("LINGUABIT_SIGNING_KEY precisa ter pelo menos 32 caracteres.")
        if not hosts:
            raise ValueError("LINGUABIT_ALLOWED_HOSTS precisa listar o domínio da demonstração.")
        limit = int(env.get("LINGUABIT_DEMO_DAILY_LIMIT") or 30)
        return cls(
            allowed_hosts=hosts,
            signing_key=key.encode("utf-8"),
            demo=DemoConfig(access_code=code, daily_limit=limit),
        )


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
    language: Literal["pt", "en"]
    personal_lines: list[str]
    rows: list[RowView]
    blocked: list[BlockedView]
    questions: list[str]
    notes: list[str]
    scorecard: ScorecardView | None
    needs_review: bool
    review_reasons: list[str]


class CvResponse(BaseModel):
    view: CvView
    state: str


class EstimateView(BaseModel):
    estimate: CvEstimate
    providers: list[str]
    message: str


class OptionView(BaseModel):
    id: str
    title: str
    text: str


class ConfigView(BaseModel):
    demo: bool
    cases: list[OptionView]
    jobs: list[OptionView]


class DocumentBody(BaseModel):
    state: str
    keep: list[int] = Field(max_length=500)
    format: Literal["docx", "txt"]


# --- signed state -------------------------------------------------------------------------
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign_state(result: CvResult, key: bytes, now: float | None = None) -> str:
    payload = json.dumps(
        {"t": int(now if now is not None else time.time()), "r": result.model_dump(mode="json")},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    mac = hmac.new(key, payload, hashlib.sha256).digest()
    return f"{_b64(payload)}.{_b64(mac)}"


def open_state(state: str, key: bytes, now: float | None = None) -> CvResult:
    try:
        body, mac = state.split(".", 1)
        payload = _unb64(body)
        if not hmac.compare_digest(hmac.new(key, payload, hashlib.sha256).digest(), _unb64(mac)):
            raise ValueError("bad signature")
        data = json.loads(payload)
        if (now if now is not None else time.time()) - int(data["t"]) > STATE_TTL_S:
            raise ValueError("expired")
        return CvResult.model_validate(data["r"])
    except (ValueError, KeyError, TypeError, binascii.Error, ValidationError) as exc:
        raise HTTPException(403, STALE_STATE) from exc


def kept_result(result: CvResult, keep: list[int]) -> CvResult:
    wanted = set(keep)
    if any(not 0 <= i < len(result.lines) for i in wanted):
        raise HTTPException(422, "Linha não encontrada.")
    lines = [ln for i, ln in enumerate(result.lines) if i in wanted]
    return result.model_copy(update={"lines": lines})


def to_view(result: CvResult, catalog: ReframeCatalog) -> CvView:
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
def to_source(
    raw: str, job: str, language: Literal["pt", "en"], kind: Literal["relato", "curriculo"]
) -> CvSource:
    if len(raw) > MAX_TEXT or len(job) > MAX_TEXT:
        raise HTTPException(413, "O texto ficou muito longo. Tente resumir em até 20 mil letras.")
    personal, account = split_header(raw)
    if not account.strip():
        raise HTTPException(422, "Não encontrei o relato das suas atividades no texto.")
    return CvSource(
        account=account,
        personal_lines=personal,
        known_names=personal[:1],
        evidence_source=kind,
        job=job.strip() or None,
        language=language,
    )


async def read_local_source(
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
        return to_source(raw, job, language, "curriculo")
    if text.strip():
        return to_source(text, job, language, "relato")
    raise HTTPException(422, "Envie um arquivo ou escreva o seu relato.")


def read_demo_source(
    file: UploadFile | None,
    text: str,
    job: str,
    case_id: str,
    job_id: str,
    language: Literal["pt", "en"],
) -> CvSource:
    """Demo (ADR-0008): only synthetic golden set cases. Any free input is refused."""
    if (file is not None and file.filename) or text.strip() or job.strip():
        raise HTTPException(422, DEMO_ONLY_CASES)
    case = demo_cases().get(case_id)
    if case is None:
        raise HTTPException(422, "Escolha um dos exemplos fictícios.")
    job_text = ""
    if job_id:
        chosen = demo_jobs().get(job_id)
        if chosen is None:
            raise HTTPException(422, "Escolha uma das vagas fictícias.")
        job_text = chosen.text
    return to_source(case.text, job_text, language, case.source)


# --- app ----------------------------------------------------------------------------------
def create_app(
    llm: ResilientLLM,
    *,
    config: WebConfig | None = None,
    catalog: ReframeCatalog | None = None,
    static_dir: Path | None = None,
    review_queue_path: Path | None = None,
    model: str = "claude-haiku-5-5",
    secondary_model: str | None = "claude-sonnet-5-5",
    free_tier: bool = False,
) -> FastAPI:
    config = config or WebConfig()
    catalog = catalog or ReframeCatalog()
    demo = config.demo
    runs: dict[str, int] = {}  # demo: runs per UTC day on this instance
    app = FastAPI(title="LinguaBit", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*config.allowed_hosts, "testserver"])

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

    def providers() -> list[str]:
        return [llm.primary.name, *(f.name for f in llm.fallbacks)]

    def check_demo_code(request: Request) -> None:
        if demo is None:
            return
        given = request.headers.get(DEMO_CODE_HEADER, "")
        if not hmac.compare_digest(given.encode("utf-8"), demo.access_code.encode("utf-8")):
            raise HTTPException(401, "Código de acesso da demonstração incorreto.")

    def count_run() -> None:
        if demo is None:
            return
        today = datetime.now(UTC).date().isoformat()
        for day in [d for d in runs if d != today]:
            del runs[day]
        if runs.get(today, 0) >= demo.daily_limit:
            raise HTTPException(429, "A demonstração chegou ao limite de hoje. Tente amanhã.")
        runs[today] = runs.get(today, 0) + 1

    async def source_from(
        request: Request,
        file: UploadFile | None,
        text: str,
        job: str,
        case_id: str,
        job_id: str,
        language: Literal["pt", "en"],
    ) -> CvSource:
        if demo is not None:
            check_demo_code(request)
            return read_demo_source(file, text, job, case_id, job_id, language)
        return await read_local_source(file, text, job, language)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "providers": providers()}

    @app.get("/api/config")
    def get_config() -> ConfigView:
        if demo is None:
            return ConfigView(demo=False, cases=[], jobs=[])
        return ConfigView(
            demo=True,
            cases=[OptionView(id=c.id, title=c.title, text=c.text) for c in demo_cases().values()],
            jobs=[OptionView(id=j.id, title=j.title, text=j.text) for j in demo_jobs().values()],
        )

    @app.post("/api/cv/estimate")
    async def estimate(
        request: Request,
        file: Upload = None,
        text: Text = "",
        job: Text = "",
        case_id: Text = "",
        job_id: Text = "",
        language: Lang = "pt",
    ) -> EstimateView:
        source = await source_from(request, file, text, job, case_id, job_id, language)
        est = estimate_cv(source, catalog, model, secondary_model)
        message = f"Vou fazer {est.calls} chamadas ao modelo {est.model}. "
        if free_tier:
            message += "Ele está no plano gratuito: custo US$ 0,00."
        else:
            message += f"Custo máximo estimado: US$ {est.usd_max:.4f}."
            if est.usd_max_secondary:
                message += (
                    f" Se o modelo principal falhar e precisar do {est.secondary_model}, "
                    f"no máximo US$ {est.usd_max_secondary:.4f}."
                )
        return EstimateView(estimate=est, providers=providers(), message=message)

    @app.post("/api/cv")
    async def run(
        request: Request,
        file: Upload = None,
        text: Text = "",
        job: Text = "",
        case_id: Text = "",
        job_id: Text = "",
        language: Lang = "pt",
    ) -> CvResponse:
        source = await source_from(request, file, text, job, case_id, job_id, language)
        count_run()
        try:
            result = run_cv_pipeline(source, AgentContext(llm=llm), catalog)
        except AgentFailure as exc:
            raise HTTPException(503, exc.user_message) from exc
        return CvResponse(
            view=to_view(result, catalog), state=sign_state(result, config.signing_key)
        )

    @app.post("/api/cv/document")
    def document(body: DocumentBody) -> Response:
        result = kept_result(open_state(body.state, config.signing_key), body.keep)
        if body.format == "txt":
            content = to_text(result).encode("utf-8")
            media = "text/plain; charset=utf-8"
        else:
            content = docx_bytes(result)
            media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        return Response(
            content,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="curriculo.{body.format}"'},
        )

    @app.get("/api/review")
    def review() -> dict[str, Any]:
        if demo is not None:  # no file queue on the demo server (ADR-0008)
            raise HTTPException(404, "A fila de revisão só existe na versão local.")
        queue: list[dict[str, Any]] = []
        if review_queue_path is not None and review_queue_path.is_file():
            for line in review_queue_path.read_text(encoding="utf-8").splitlines()[-50:]:
                if line.strip():
                    entry = json.loads(line)
                    queue.append({k: entry.get(k) for k in ("at", "task", "reason")})
        return {"queue": list(reversed(queue))}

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
