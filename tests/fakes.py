"""Scripted LLM client for pipeline and CLI tests: answers by task name, records every request."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from linguabit.llm.resilient import MemoryReviewQueue, RecordingNotifier, ResilientLLM
from linguabit.llm.types import CostEstimate, LLMRequest, LLMResponse

Answer = dict[str, Any] | Callable[[LLMRequest], dict[str, Any]]


@dataclass
class ScriptedClient:
    answers: dict[str, Answer]
    name: str = "fake"
    default_model: str = "fake-model"
    requests: list[LLMRequest] = field(default_factory=list)

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        return CostEstimate(
            task=request.task,
            provider=self.name,
            model=model or self.default_model,
            input_tokens=100,
            max_output_tokens=request.max_tokens,
            usd_max=0.0,
        )

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        self.requests.append(request)
        answer = self.answers[request.task]
        data = answer(request) if callable(answer) else answer
        return LLMResponse(
            provider=self.name,
            model=model or self.default_model,
            text=json.dumps(data, ensure_ascii=False),
            input_tokens=100,
            output_tokens=50,
            usd=0.0,
        )

    def sent(self, task: str) -> list[str]:
        return [m.content for r in self.requests if r.task == task for m in r.messages]


def scripted_llm(answers: dict[str, Answer]) -> tuple[ResilientLLM, ScriptedClient]:
    client = ScriptedClient(answers)
    llm = ResilientLLM(
        primary=client,
        notifier=RecordingNotifier(),
        review_queue=MemoryReviewQueue(),
        sleep=lambda _s: None,
    )
    return llm, client
