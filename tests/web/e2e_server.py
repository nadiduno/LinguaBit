"""Server for the Playwright E2E tests: the real API and build, with a scripted LLM.

Run by web/playwright.config.ts. Never calls a real model.
Usage: python e2e_server.py PORT [demo]   (demo: the Vercel demo mode of ADR-0008)
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any

import uvicorn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]

from fakes import scripted_llm  # noqa: E402
from linguabit.llm.resilient import FileReviewQueue  # noqa: E402
from linguabit.web.api import DemoConfig, WebConfig, create_app  # noqa: E402

DEMO_CODE = "e2e-demo-code"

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


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
    llm, _ = scripted_llm({"recruiter_analyst": ANALYSIS, "resume_writer": WRITER})
    queue = Path(tempfile.mkdtemp(prefix="linguabit-e2e-")) / "review_queue.jsonl"
    llm.review_queue = FileReviewQueue(queue)  # so the review page has entries to show
    if len(sys.argv) > 2 and sys.argv[2] == "demo":
        config = WebConfig(allowed_hosts=["127.0.0.1"], demo=DemoConfig(access_code=DEMO_CODE))
        app = create_app(
            llm,
            config=config,
            static_dir=ROOT / "web" / "dist",
            secondary_model=None,
            free_tier=True,
        )
    else:
        app = create_app(llm, static_dir=ROOT / "web" / "dist", review_queue_path=queue)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
