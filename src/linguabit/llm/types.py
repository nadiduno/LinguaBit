"""Provider-neutral request, response and error types for LLM calls."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Effort = Literal["low", "medium", "high"]


class ChatMessage(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["user", "assistant"]
    content: str


class LLMRequest(BaseModel):
    """One LLM call. ``system_prefix`` is the cached persona (D6)."""

    model_config = ConfigDict(frozen=True)

    task: str
    system_prefix: str
    system: str
    messages: list[ChatMessage] = Field(min_length=1)
    model: str | None = None
    max_tokens: int = Field(default=4096, gt=0)
    effort: Effort = "low"
    output_schema: dict[str, Any] | None = None


class CostEstimate(BaseModel):
    model_config = ConfigDict(frozen=True)

    task: str
    provider: str
    model: str
    input_tokens: int
    max_output_tokens: int
    usd_max: float

    def summary(self) -> str:
        """Short pt-BR line for the admin and the CLI (R7)."""
        return (
            f"Custo estimado [{self.task}] {self.provider}/{self.model}: "
            f"{self.input_tokens} tokens de entrada, até {self.max_output_tokens} de saída, "
            f"no máximo US$ {self.usd_max:.4f}"
        )


class LLMResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider: str
    model: str
    text: str
    input_tokens: int
    output_tokens: int
    usd: float
    stop_reason: str | None = None


class LLMError(Exception):
    """Base class for LLM failures that the failure policy handles."""


class NoCreditError(LLMError):
    """The paid provider has no credit; switch to the local provider (ADR-0002)."""


class LLMUnavailableError(LLMError):
    """Transient failure (network, overload, rate limit): retry with backoff."""


class LLMRefusalError(LLMError):
    """The model declined the request."""


class QueuedForReviewError(LLMError):
    """Every option failed; the request went to the educator review queue."""
