"""Provider chain built from .env values (ADR-0002, ADR-0006)."""

from dataclasses import dataclass

from linguabit.llm.client import LLMClient
from linguabit.llm.factory import GEMINI_FREE_WARNING, LLMConfig, build_llm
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


def test_gemini_free_tier_is_default_after_ollama_with_warning() -> None:
    providers, warnings = build({"GEMINI_API_KEY": "x"})  # pragma: allowlist secret
    assert providers == ["anthropic", "ollama", "gemini"]
    assert warnings == [GEMINI_FREE_WARNING]
    assert LLMConfig.from_env({}).gemini_tier == "free"


def test_gemini_paid_tier_has_no_warning() -> None:
    env = {"GEMINI_API_KEY": "x", "GEMINI_TIER": "paid"}  # pragma: allowlist secret
    providers, warnings = build(env)
    assert providers == ["anthropic", "ollama", "gemini"]
    assert warnings == []


def test_free_gemini_client_reports_zero_cost() -> None:
    from linguabit.llm.gemini_client import GeminiClient

    client = GeminiClient(api_key="x", free_tier=True)  # pragma: allowlist secret
    assert client._cost("gemini-3.5-flash-lite", 10_000, 4_096) == 0.0
    paid = GeminiClient(api_key="x")  # pragma: allowlist secret
    assert paid._cost("gemini-3.5-flash-lite", 10_000, 4_096) > 0


def test_ollama_think_flag_parsing() -> None:
    assert LLMConfig.from_env({}).ollama_think is None
    assert LLMConfig.from_env({"OLLAMA_THINK": "false"}).ollama_think is False
    assert LLMConfig.from_env({"OLLAMA_THINK": "TRUE"}).ollama_think is True


def test_ollama_primary_falls_back_to_gemini() -> None:
    env = {
        "LLM_PROVIDER": "ollama",
        "GEMINI_API_KEY": "x",  # pragma: allowlist secret
    }
    providers, _ = build(env)
    assert providers == ["ollama", "gemini"]


def test_auto_without_anthropic_key_starts_at_ollama() -> None:
    from linguabit.llm.factory import NO_ANTHROPIC_KEY_WARNING

    env = {"LLM_PROVIDER": "auto", "GEMINI_API_KEY": "x"}  # pragma: allowlist secret
    chain = build_llm(
        LLMConfig.from_env(env),
        RecordingNotifier(),
        MemoryReviewQueue(),
        ollama_client=Stub("ollama"),
        gemini_client=Stub("gemini"),
    )
    assert chain.providers == ["ollama", "gemini"]
    assert NO_ANTHROPIC_KEY_WARNING in chain.warnings


def test_anthropic_key_from_env_reaches_the_sdk() -> None:
    env = {"ANTHROPIC_API_KEY": "sk-test"}  # pragma: allowlist secret
    chain = build_llm(
        LLMConfig.from_env(env),
        RecordingNotifier(),
        MemoryReviewQueue(),
        ollama_client=Stub("ollama"),
    )
    assert chain.providers == ["anthropic", "ollama"]
    assert chain.llm.primary._sdk.api_key == "sk-test"  # type: ignore[attr-defined]  # pragma: allowlist secret


def test_gemini_provider_uses_only_gemini() -> None:
    env = {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "x"}  # pragma: allowlist secret
    providers, warnings = build(env)
    assert providers == ["gemini"]
    assert warnings == [GEMINI_FREE_WARNING]


def test_gemini_provider_without_key_is_a_config_error() -> None:
    import pytest

    from linguabit.llm.factory import ConfigError

    with pytest.raises(ConfigError):
        build({"LLM_PROVIDER": "gemini"})
