"""Demo mode for Vercel (ADR-0008): synthetic cases only, access code, daily limit, config."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from fakes import ScriptedClient, scripted_llm
from linguabit.web.api import DemoConfig, WebConfig, create_app
from linguabit.web.demo import demo_cases, demo_jobs
from linguabit.web.vercel import build_demo_app

CODE = "demo-code-123"
H = {"X-LinguaBit": "1", "X-Demo-Code": CODE, "Host": "linguabit-demo.vercel.app"}
ANALYSIS: dict[str, Any] = {
    "strengths": [],
    "gaps": [],
    "suggested_reframes": [],
    "off_catalog_evidence_ids": [],
    "questions": [],
}
WRITER: dict[str, Any] = {
    "lines": [{"section": "experiencia", "text": "Venda de arepas", "evidence_ids": ["ev-001"]}]
}
ENV = {
    "GEMINI_API_KEY": "test-key",  # pragma: allowlist secret
    "LINGUABIT_DEMO_CODE": CODE,
    "LINGUABIT_SIGNING_KEY": "s" * 32,
    "LINGUABIT_ALLOWED_HOSTS": "linguabit-demo.vercel.app",
}


@pytest.fixture
def demo() -> tuple[TestClient, ScriptedClient]:
    llm, client = scripted_llm({"recruiter_analyst": ANALYSIS, "resume_writer": WRITER})
    config = WebConfig(
        allowed_hosts=["linguabit-demo.vercel.app"],
        signing_key=b"s" * 32,
        demo=DemoConfig(access_code=CODE, daily_limit=2),
    )
    app = create_app(llm, config=config, secondary_model=None, free_tier=True)
    return TestClient(app), client


def test_cases_come_from_the_synthetic_golden_set() -> None:
    cases, jobs = demo_cases(), demo_jobs()
    assert "cv-informal-work" in cases and "cv-pii" in cases
    assert cases["cv-pii"].source == "curriculo"
    assert "cv-job-injection" not in cases  # only a job, no account
    assert set(jobs) == {"cv-scorecard", "cv-job-injection"}


def test_config_lists_cases_and_jobs(demo: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = demo
    body = c.get("/api/config", headers=H).json()
    assert body["demo"] is True
    assert {"id", "title", "text"} <= set(body["cases"][0])
    assert len(body["jobs"]) == 2


def test_free_input_is_refused_in_demo(demo: tuple[TestClient, ScriptedClient]) -> None:
    """No real data reaches the server or the LLM: text, files and free jobs are refused."""
    c, client = demo
    for data, files in [
        ({"text": "Meu relato real"}, None),
        ({"case_id": "cv-gap", "job": "Vaga real"}, None),
        ({"case_id": "cv-gap"}, {"file": ("cv.txt", b"relato", "text/plain")}),
        ({"case_id": "nao-existe"}, None),
        ({"case_id": "cv-gap", "job_id": "nao-existe"}, None),
    ]:
        r = c.post("/api/cv", data=data, files=files, headers=H)
        assert r.status_code == 422, data
    assert client.requests == []


def test_access_code_is_required(demo: tuple[TestClient, ScriptedClient]) -> None:
    c, client = demo
    wrong = {**H, "X-Demo-Code": "nope"}
    assert c.post("/api/cv/estimate", data={"case_id": "cv-gap"}, headers=wrong).status_code == 401
    assert c.post("/api/cv", data={"case_id": "cv-gap"}, headers=wrong).status_code == 401
    assert client.requests == []


def test_demo_run_estimate_says_free_and_download_works(
    demo: tuple[TestClient, ScriptedClient],
) -> None:
    c, _ = demo
    est = c.post("/api/cv/estimate", data={"case_id": "cv-no-metrics"}, headers=H).json()
    assert "plano gratuito: custo US$ 0,00" in est["message"]
    r = c.post("/api/cv", data={"case_id": "cv-scorecard", "job_id": "cv-scorecard"}, headers=H)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["view"]["scorecard"] is not None
    doc = c.post(
        "/api/cv/document",
        json={"state": body["state"], "keep": [0], "format": "txt"},
        headers=H,
    )
    assert doc.status_code == 200 and "Venda de arepas" in doc.text


def test_daily_limit(demo: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = demo
    for _ in range(2):
        assert c.post("/api/cv", data={"case_id": "cv-gap"}, headers=H).status_code == 200
    r = c.post("/api/cv", data={"case_id": "cv-gap"}, headers=H)
    assert r.status_code == 429 and "limite de hoje" in r.json()["detail"]


def test_review_queue_does_not_exist_in_demo(demo: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = demo
    assert c.get("/api/review", headers=H).status_code == 404


def test_only_configured_hosts(demo: tuple[TestClient, ScriptedClient]) -> None:
    c, _ = demo
    assert c.get("/api/health", headers={"Host": "127.0.0.1"}).status_code == 400
    assert c.get("/api/health", headers={"Host": "linguabit-demo.vercel.app"}).status_code == 200


@pytest.mark.parametrize(
    ("missing", "message"),
    [
        ("GEMINI_API_KEY", "GEMINI_API_KEY"),
        ("LINGUABIT_DEMO_CODE", "LINGUABIT_DEMO_CODE"),
        ("LINGUABIT_SIGNING_KEY", "LINGUABIT_SIGNING_KEY"),
        ("LINGUABIT_ALLOWED_HOSTS", "LINGUABIT_ALLOWED_HOSTS"),
    ],
)
def test_demo_refuses_to_start_without_secrets(missing: str, message: str) -> None:
    env = {k: v for k, v in ENV.items() if k != missing}
    with pytest.raises(ValueError, match=message):
        build_demo_app(env)


def test_demo_app_uses_only_gemini_free_tier() -> None:
    app = build_demo_app(ENV)
    c = TestClient(app)
    assert c.get("/api/health", headers=H).json()["providers"] == ["gemini"]


def test_demo_text_has_no_pii_scan_annotation() -> None:
    """The golden set marks synthetic PII lines for the scanner; people must not see the mark,
    and it must not stop split_header from treating the line as personal data."""
    texts = [c.text for c in demo_cases().values()] + [j.text for j in demo_jobs().values()]
    assert texts and not any("pii-scan" in t for t in texts)
    assert demo_cases()["cv-pii"].text.splitlines()[3].endswith("99999-0000")
