"""Web API: resume flow, signed stateless result, download and hardening (Phases 4 and 5)."""

from __future__ import annotations

import base64
import io
import json
import time
from pathlib import Path
from typing import Any

import docx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from fakes import ScriptedClient, scripted_llm
from linguabit.career.pipeline import CvResult
from linguabit.web.api import create_app, open_state, sign_state

H = {"X-LinguaBit": "1"}
ACCOUNT = (
    "Mariela Rondón\nmariela.rondon@example.com\n\n"  # pii-scan: synthetic
    "Vendo arepas por encomenda.\nAtendo clientes pelo WhatsApp.\n"
)
JOB = "Atendente de loja. Atendimento ao público. Sistema de caixa."
ANALYSIS: dict[str, Any] = {
    "strengths": [{"text": "Atendimento a clientes", "evidence_ids": ["ev-002"]}],
    "gaps": [],
    "suggested_reframes": [{"reframe_id": "RQ01", "evidence_ids": ["ev-001"]}],
    "off_catalog_evidence_ids": [],
    "questions": ["Mais ou menos quantos pedidos por semana?"],
}
WRITER: dict[str, Any] = {
    "lines": [
        {
            "section": "experiencia",
            "text": "Produção e venda de arepas por encomenda",
            "evidence_ids": ["ev-001"],
            "reframe_id": "RQ01",
        },
        {
            "section": "habilidades",
            "text": "Atendimento a clientes pelo WhatsApp",
            "evidence_ids": ["ev-002"],
            "reframe_id": None,
        },
        {"section": "experiencia", "text": "Gerente de vendas", "evidence_ids": ["ev-001"]},
    ]
}


@pytest.fixture
def api() -> tuple[TestClient, ScriptedClient]:
    llm, client = scripted_llm({"recruiter_analyst": ANALYSIS, "resume_writer": WRITER})
    return TestClient(create_app(llm, secondary_model="claude-sonnet-5-5")), client


def run_cv(c: TestClient, **form: str) -> dict[str, Any]:
    response = c.post("/api/cv", data={"text": ACCOUNT, "job": JOB, **form}, headers=H)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def document(c: TestClient, state: str, keep: list[int], fmt: str = "txt") -> Any:
    return c.post("/api/cv/document", json={"state": state, "keep": keep, "format": fmt}, headers=H)


def test_estimate_comes_before_any_llm_call(api: tuple[TestClient, ScriptedClient]) -> None:
    c, client = api
    r = c.post("/api/cv/estimate", data={"text": ACCOUNT}, headers=H)
    assert r.status_code == 200
    body = r.json()
    assert body["estimate"]["calls"] == 2 and body["estimate"]["usd_max"] > 0
    assert "Custo máximo estimado: US$" in body["message"]
    assert client.requests == []  # R7: nothing sent yet


def test_resume_view_has_before_after_evidence_and_type(
    api: tuple[TestClient, ScriptedClient],
) -> None:
    c, client = api
    view = run_cv(c)["view"]
    first, second = view["rows"]
    assert first["before"] == "Vendo arepas por encomenda."
    assert first["after"] == "Produção e venda de arepas por encomenda"
    assert first["kind"] == "reenquadramento" and first["kind_label"].startswith("Reenquadramento")
    assert second["kind"] == "reescrita"
    assert view["blocked"] == [
        {"text": "Gerente de vendas", "reasons": ["Usa um cargo maior do que o que você contou"]}
    ]
    assert view["personal_lines"][0] == "Mariela Rondón"
    assert view["needs_review"] and view["review_reasons"]
    assert any(i["status"] == "lacuna" for i in view["scorecard"]["items"])
    assert "Mariela" not in " ".join(client.sent("recruiter_analyst"))


def test_person_decides_lines_then_downloads(api: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = api
    state = run_cv(c)["state"]

    txt = document(c, state, keep=[0])
    assert txt.headers["content-disposition"] == 'attachment; filename="curriculo.txt"'
    assert "arepas" in txt.text and "WhatsApp" not in txt.text and "Gerente" not in txt.text

    d = document(c, state, keep=[0, 1], fmt="docx")
    doc = docx.Document(io.BytesIO(d.content))
    texts = [p.text for p in doc.paragraphs]
    assert texts[0] == "Mariela Rondón" and not doc.tables
    assert any("WhatsApp" in t for t in texts)
    assert document(c, state, keep=[7]).status_code == 422


def test_server_keeps_nothing_between_requests(api: tuple[TestClient, ScriptedClient]) -> None:
    """Stateless (ADR-0008): the only copy of the result is the signed state in the browser."""
    c, _ = api
    state = run_cv(c)["state"]
    app_state = vars(c.app.state)["_state"]  # type: ignore[attr-defined]
    assert "Mariela" not in repr(app_state) and "arepas" not in repr(app_state)
    assert document(c, state, keep=[0]).status_code == 200


def test_tampered_or_expired_state_is_refused(api: tuple[TestClient, ScriptedClient]) -> None:
    """R2: a line edited in the browser (e.g. the blocked "Gerente") never reaches the file."""
    c, _ = api
    state = run_cv(c)["state"]
    body, mac = state.split(".")
    payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    payload["r"]["lines"][0]["text"] = "Gerente de vendas"
    forged = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    r = document(c, f"{forged}.{mac}", keep=[0])
    assert r.status_code == 403 and "Monte o currículo de novo" in r.json()["detail"]
    assert document(c, "garbage", keep=[0]).status_code == 403

    key = b"k" * 32
    old = sign_state(CvResult.model_validate(payload["r"]), key, now=time.time() - 3 * 3600)
    with pytest.raises(HTTPException):
        open_state(old, key)
    with pytest.raises(HTTPException):
        open_state(sign_state(CvResult.model_validate(payload["r"]), b"x" * 32), key)


def test_review_page_shows_only_task_and_reason(tmp_path: Path) -> None:
    queue = tmp_path / "review_queue.jsonl"
    queue.write_text(
        json.dumps({"at": "2026-12-17T10:00:00+00:00", "task": "cv", "reason": "x", "extra": 1})
        + "\n",
        encoding="utf-8",
    )
    llm, _ = scripted_llm({})
    c = TestClient(create_app(llm, review_queue_path=queue))
    assert c.get("/api/review").json() == {
        "queue": [{"at": "2026-12-17T10:00:00+00:00", "task": "cv", "reason": "x"}]
    }


def test_state_changes_need_the_custom_header(api: tuple[TestClient, ScriptedClient]) -> None:
    c, client = api
    assert c.post("/api/cv", data={"text": ACCOUNT}).status_code == 403
    assert c.post("/api/cv/estimate", data={"text": ACCOUNT}).status_code == 403
    assert client.requests == []


def test_other_hosts_are_refused(api: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = api
    assert c.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    ok = c.get("/api/health", headers={"Host": "127.0.0.1:8765"})
    assert ok.status_code == 200
    assert ok.headers["content-security-policy"].startswith("default-src 'self'")
    assert ok.headers["x-frame-options"] == "DENY" and ok.headers["cache-control"] == "no-store"


def test_upload_limits_and_types(api: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = api
    exe = {"file": ("cv.exe", b"MZ", "application/octet-stream")}
    assert c.post("/api/cv/estimate", files=exe, headers=H).status_code == 415
    big = {"file": ("cv.txt", b"a" * (5 * 2**20 + 1), "text/plain")}
    assert c.post("/api/cv/estimate", files=big, headers=H).status_code == 413
    assert c.post("/api/cv/estimate", data={"text": "  "}, headers=H).status_code == 422
    txt = {"file": ("cv.txt", ACCOUNT.encode(), "text/plain")}
    assert c.post("/api/cv/estimate", files=txt, headers=H).status_code == 200


def test_llm_failure_is_explained(api: tuple[TestClient, ScriptedClient]) -> None:
    llm, _ = scripted_llm({"recruiter_analyst": {"nope": 1}, "resume_writer": WRITER})
    c = TestClient(create_app(llm))
    r = c.post("/api/cv", data={"text": ACCOUNT}, headers=H)
    assert r.status_code == 503
    assert "Avisei a equipe" in r.json()["detail"]
