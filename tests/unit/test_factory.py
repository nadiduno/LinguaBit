"""Provider chain built from .env values (ADR-0002, ADR-0006)."""

from dataclasses import dataclass

from linguabit.llm.client import LLMClient
from linguabit.llm.factory import LLMConfig, build_llm
from linguabit.llm.resilient import MemoryReviewQueue, RecordingNotifier
from linguabit.llm.types import CostEstimate, LLMRequest, LLMResponse


@dataclass
class Stub:
    name: str
    default_model: str = "m"

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        raise NotImplementedError

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        raise NotImplementedError


def build(env: dict[str, str]) -> tuple[list[str], list[str]]:
    clients: dict[str, LLMClient] = {
        "anthropic_client": Stub("anthropic"),
        "ollama_client": Stub("ollama"),
        "gemini_client": Stub("gemini"),
    }
    chain = build_llm(LLMConfig.from_env(env), RecordingNotifier(), MemoryReviewQueue(), **clients)
    return chain.providers, chain.warnings


def test_auto_without_gemini_key() -> None:
    providers, warnings = build({"LLM_PROVIDER": "auto"})
    assert providers == ["anthropic", "ollama"]
    assert warnings == []


def test_auto_with_paid_gemini_comes_after_ollama() -> None:
    env = {"GEMINI_API_KEY": "x", "GEMINI_PAID_TIER": "true"}  # pragma: allowlist secret
    providers, _ = build(env)
    assert providers == ["anthropic", "ollama", "gemini"]


def test_gemini_free_tier_is_refused_with_warning() -> None:
    providers, warnings = build({"GEMINI_API_KEY": "x"})  # pragma: allowlist secret
    assert "gemini" not in providers
    assert warnings and "GEMINI_PAID_TIER" in warnings[0]


def test_ollama_think_flag_parsing() -> None:
    assert LLMConfig.from_env({}).ollama_think is None
    assert LLMConfig.from_env({"OLLAMA_THINK": "false"}).ollama_think is False
    assert LLMConfig.from_env({"OLLAMA_THINK": "TRUE"}).ollama_think is True


def test_ollama_primary_falls_back_to_gemini() -> None:
    env = {
        "LLM_PROVIDER": "ollama",
        "GEMINI_API_KEY": "x",  # pragma: allowlist secret
        "GEMINI_PAID_TIER": "TRUE",
    }
    providers, _ = build(env)
    assert providers == ["ollama", "gemini"]
