"""Cassette replay for HTTP-level contract tests. No test talks to a real API."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
import yaml

from linguabit.llm.anthropic_client import AnthropicClient
from linguabit.llm.gemini_client import GeminiClient
from linguabit.llm.ollama_client import OllamaClient

CASSETTES = Path(__file__).parent / "cassettes"


@dataclass
class Cassette:
    interactions: list[dict[str, Any]]
    requests: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def load(cls, name: str) -> Cassette:
        data = yaml.safe_load((CASSETTES / f"{name}.yaml").read_text(encoding="utf-8"))
        return cls(interactions=list(data["interactions"]))

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        if not self.interactions:
            raise AssertionError(f"unexpected request {request.method} {request.url.path}")
        expected = self.interactions.pop(0)
        assert request.method == expected["request"]["method"]
        assert request.url.path == expected["request"]["path"]
        body = json.loads(request.content) if request.content else None
        self.requests.append({"path": request.url.path, "url": str(request.url), "body": body})
        resp = expected["response"]
        return httpx2.Response(resp["status"], json=resp["json"])

    @property
    def exhausted(self) -> bool:
        return not self.interactions

    def sent_text(self) -> str:
        return json.dumps([r["body"] for r in self.requests], ensure_ascii=False)


def anthropic_from(cassette: Cassette) -> AnthropicClient:
    sdk = anthropic.Anthropic(
        api_key="cassette-replay",  # pragma: allowlist secret
        base_url="http://cassette.test",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(cassette.handler)),
    )
    return AnthropicClient(sdk=sdk)


def gemini_from(cassette: Cassette) -> GeminiClient:
    http = httpx2.Client(
        base_url="http://gemini.test/v1beta", transport=httpx2.MockTransport(cassette.handler)
    )
    return GeminiClient(api_key="cassette-replay", http=http)  # pragma: allowlist secret


def ollama_from(cassette: Cassette) -> OllamaClient:
    http = httpx2.Client(
        base_url="http://ollama.test", transport=httpx2.MockTransport(cassette.handler)
    )
    return OllamaClient(http=http)


@pytest.fixture
def h(tmp_path: Path) -> Any:
    """Bot harness (tests/bot/bot_harness.py), imported lazily: only tests/bot is on the path."""
    from bot_harness import make_harness

    return make_harness(tmp_path)
