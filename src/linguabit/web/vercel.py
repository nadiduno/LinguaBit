"""Demo app for Vercel (ADR-0008): synthetic cases only, Gemini free tier only, no disk.

Environment (Vercel project settings, never in the repository):
- ``GEMINI_API_KEY``: the only provider. No Anthropic key on Vercel; Ollama does not exist there.
- ``LINGUABIT_DEMO_CODE``: access code people type in the page (at least 8 characters).
- ``LINGUABIT_SIGNING_KEY``: HMAC key for the signed result (at least 32 characters).
- ``LINGUABIT_ALLOWED_HOSTS``: the demo domain(s), comma-separated.
- ``LINGUABIT_DEMO_DAILY_LIMIT``: resumes per day per instance (default 30).
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass

from fastapi import FastAPI

from linguabit.data_files import REPO_ROOT
from linguabit.llm.gemini_client import GeminiClient
from linguabit.llm.pricing import GEMINI_FLASH_LITE
from linguabit.llm.resilient import PrintNotifier, ResilientLLM
from linguabit.web.api import WebConfig, create_app


@dataclass
class LogReviewQueue:
    """The demo has no writable disk: review items go to the log, task and reason only (R4)."""

    def enqueue(self, task: str, reason: str) -> None:
        print(f"review_queue task={task} reason={reason}", file=sys.stderr)


def build_demo_app(env: Mapping[str, str]) -> FastAPI:
    key = env.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("GEMINI_API_KEY é obrigatório na demonstração.")
    model = env.get("GEMINI_MODEL") or GEMINI_FLASH_LITE
    llm = ResilientLLM(
        primary=GeminiClient(api_key=key, default_model=model, free_tier=True),
        notifier=PrintNotifier(),
        review_queue=LogReviewQueue(),
    )
    return create_app(
        llm,
        config=WebConfig.demo_from_env(env),
        static_dir=REPO_ROOT / "web" / "dist",
        model=model,
        secondary_model=None,
        free_tier=True,
    )
