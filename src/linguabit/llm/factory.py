"""Builds the provider chain from configuration (.env), enforcing ADR-0002 and ADR-0006."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from linguabit.llm.anthropic_client import AnthropicClient
from linguabit.llm.client import LLMClient
from linguabit.llm.gemini_client import GeminiClient
from linguabit.llm.ollama_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from linguabit.llm.pricing import GEMINI_FLASH_LITE, HAIKU, SONNET
from linguabit.llm.resilient import CostNotifier, ResilientLLM, ReviewQueue


def _optional_bool(value: str) -> bool | None:
    value = value.strip().lower()
    if value in {"true", "1", "yes"}:
        return True
    if value in {"false", "0", "no"}:
        return False
    return None


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "auto"  # auto | anthropic | ollama
    default_model: str = HAIKU
    secondary_model: str = SONNET
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = DEFAULT_OLLAMA_MODEL
    ollama_think: bool | None = None
    gemini_api_key: str = ""
    gemini_model: str = GEMINI_FLASH_LITE
    gemini_paid_tier: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> LLMConfig:
        return cls(
            provider=env.get("LLM_PROVIDER", "auto") or "auto",
            default_model=env.get("LLM_DEFAULT_MODEL") or HAIKU,
            secondary_model=env.get("LLM_SECONDARY_MODEL") or SONNET,
            ollama_host=env.get("OLLAMA_HOST") or "http://localhost:11434",
            ollama_model=env.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL,
            ollama_think=_optional_bool(env.get("OLLAMA_THINK", "")),
            gemini_api_key=env.get("GEMINI_API_KEY", ""),
            gemini_model=env.get("GEMINI_MODEL") or GEMINI_FLASH_LITE,
            gemini_paid_tier=env.get("GEMINI_PAID_TIER", "").strip().lower() == "true",
        )


@dataclass
class Chain:
    llm: ResilientLLM
    warnings: list[str] = field(default_factory=list)

    @property
    def providers(self) -> list[str]:
        return [self.llm.primary.name, *(f.name for f in self.llm.fallbacks)]


def build_llm(
    config: LLMConfig,
    notifier: CostNotifier,
    review_queue: ReviewQueue,
    *,
    anthropic_client: LLMClient | None = None,
    ollama_client: LLMClient | None = None,
    gemini_client: LLMClient | None = None,
) -> Chain:
    warnings: list[str] = []
    ollama = ollama_client or OllamaClient(
        host=config.ollama_host, default_model=config.ollama_model, think=config.ollama_think
    )

    gemini: LLMClient | None = None
    if config.gemini_api_key:
        if config.gemini_paid_tier:
            gemini = gemini_client or GeminiClient(
                api_key=config.gemini_api_key, default_model=config.gemini_model
            )
        else:
            warnings.append(
                "Gemini desativado: confirme GEMINI_PAID_TIER=true. No plano gratuito o Google "
                "usa os textos para treinar modelos e pessoas podem lê-los (R4, ADR-0006)."
            )

    if config.provider == "ollama":
        primary: LLMClient = ollama
        secondary = None
        fallbacks: list[LLMClient] = [gemini] if gemini else []
    else:
        primary = anthropic_client or AnthropicClient(default_model=config.default_model)
        secondary = config.secondary_model
        fallbacks = [ollama] if config.provider == "auto" else []
        if gemini:
            fallbacks.append(gemini)

    llm = ResilientLLM(
        primary=primary,
        notifier=notifier,
        review_queue=review_queue,
        secondary_model=secondary,
        fallbacks=fallbacks,
    )
    return Chain(llm=llm, warnings=warnings)
