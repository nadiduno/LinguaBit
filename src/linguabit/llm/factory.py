"""Builds the provider chain from configuration (.env), following ADR-0002 and ADR-0007."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from linguabit.llm.anthropic_client import AnthropicClient
from linguabit.llm.client import LLMClient
from linguabit.llm.gemini_client import GeminiClient
from linguabit.llm.ollama_client import DEFAULT_OLLAMA_MODEL, OllamaClient
from linguabit.llm.pricing import GEMINI_FLASH_LITE, HAIKU, SONNET
from linguabit.llm.resilient import CostNotifier, ResilientLLM, ReviewQueue

# Shown to the admin every time the chain is built with the free tier (R4, ADR-0007).
GEMINI_FREE_WARNING = (
    "Gemini no plano gratuito: os textos enviados (já sem nomes, documentos, contatos e atributos "
    "sensíveis) podem ser usados pelo Google para treinar modelos e lidos por pessoas revisoras. "
    "Informe isso no aviso de privacidade e no consentimento (ADR-0007)."
)


class ConfigError(ValueError):
    """Invalid provider configuration in .env; the CLI shows the message and exits."""


# gemini: Gemini only, no Anthropic and no Ollama (no credit, no local GPU).
NO_GEMINI_KEY_ERROR = "LLM_PROVIDER=gemini precisa de GEMINI_API_KEY no .env."
# auto without ANTHROPIC_API_KEY: start at Ollama instead of failing on every message (ADR-0002).
NO_ANTHROPIC_KEY_WARNING = (
    "ANTHROPIC_API_KEY vazia: com LLM_PROVIDER=auto, a cadeia começa pelo Ollama (ADR-0002)."
)


def _optional_bool(value: str) -> bool | None:
    value = value.strip().lower()
    if value in {"true", "1", "yes"}:
        return True
    if value in {"false", "0", "no"}:
        return False
    return None


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "auto"  # auto | anthropic | ollama | gemini
    anthropic_api_key: str = ""
    default_model: str = HAIKU
    secondary_model: str = SONNET
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = DEFAULT_OLLAMA_MODEL
    ollama_think: bool | None = None
    gemini_api_key: str = ""
    gemini_model: str = GEMINI_FLASH_LITE
    gemini_tier: str = "free"  # free | paid (ADR-0007)

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> LLMConfig:
        return cls(
            provider=env.get("LLM_PROVIDER", "auto") or "auto",
            anthropic_api_key=env.get("ANTHROPIC_API_KEY", ""),
            default_model=env.get("LLM_DEFAULT_MODEL") or HAIKU,
            secondary_model=env.get("LLM_SECONDARY_MODEL") or SONNET,
            ollama_host=env.get("OLLAMA_HOST") or "http://localhost:11434",
            ollama_model=env.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL,
            ollama_think=_optional_bool(env.get("OLLAMA_THINK", "")),
            gemini_api_key=env.get("GEMINI_API_KEY", ""),
            gemini_model=env.get("GEMINI_MODEL") or GEMINI_FLASH_LITE,
            gemini_tier="paid" if env.get("GEMINI_TIER", "").strip().lower() == "paid" else "free",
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
        free = config.gemini_tier == "free"
        gemini = gemini_client or GeminiClient(
            api_key=config.gemini_api_key, default_model=config.gemini_model, free_tier=free
        )
        if free:
            warnings.append(GEMINI_FREE_WARNING)

    if config.provider == "gemini":
        if gemini is None:
            raise ConfigError(NO_GEMINI_KEY_ERROR)
        llm = ResilientLLM(primary=gemini, notifier=notifier, review_queue=review_queue)
        return Chain(llm=llm, warnings=warnings)

    use_anthropic = config.provider != "ollama"
    if config.provider == "auto" and not config.anthropic_api_key and anthropic_client is None:
        use_anthropic = False
        warnings.append(NO_ANTHROPIC_KEY_WARNING)

    if not use_anthropic:
        primary: LLMClient = ollama
        secondary = None
        fallbacks: list[LLMClient] = [gemini] if gemini else []
    else:
        primary = anthropic_client or AnthropicClient(
            default_model=config.default_model, api_key=config.anthropic_api_key or None
        )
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
