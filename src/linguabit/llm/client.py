"""The provider interface every LLM client implements."""

from __future__ import annotations

from typing import Protocol

from linguabit.llm.types import CostEstimate, LLMRequest, LLMResponse


class LLMClient(Protocol):
    name: str
    default_model: str

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate: ...

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse: ...
