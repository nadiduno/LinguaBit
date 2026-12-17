"""Local web API: resume flow, human decisions, download, erasure and hardening (Phase 4)."""

from __future__ import annotations

import io
from typing import Any

import docx
import pytest
from fastapi.testclient import TestClient

from fakes import ScriptedClient, scripted_llm
from linguabit.web.api import create_app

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
    view = run_cv(c)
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
    view = run_cv(c)
    sid = view["id"]
    r = c.patch(f"/api/cv/{sid}/lines/1", json={"keep": False}, headers=H)
    assert r.json()["rows"][1]["keep"] is False

    txt = c.get(f"/api/cv/{sid}/download/txt")
    assert txt.headers["content-disposition"] == 'attachment; filename="curriculo.txt"'
    assert "arepas" in txt.text and "WhatsApp" not in txt.text and "Gerente" not in txt.text

    d = c.get(f"/api/cv/{sid}/download/docx")
    document = docx.Document(io.BytesIO(d.content))
    texts = [p.text for p in document.paragraphs]
    assert texts[0] == "Mariela Rondón" and not document.tables


def test_delete_my_data_forgets_the_resume(api: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = api
    sid = run_cv(c)["id"]
    assert c.delete(f"/api/cv/{sid}", headers=H).status_code == 204
    assert c.get(f"/api/cv/{sid}").status_code == 404
    assert c.get(f"/api/cv/{sid}/download/txt").status_code == 404
    assert c.delete(f"/api/cv/{sid}", headers=H).status_code == 204  # idempotent
    assert c.app.state.sessions.items == {}  # type: ignore[attr-defined]


def test_review_page_lists_resumes_needing_review(api: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = api
    sid = run_cv(c)["id"]
    body = c.get("/api/review").json()
    assert body["sessions"][0]["id"] == sid
    assert "bloqueadas" in body["sessions"][0]["reasons"][0]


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
