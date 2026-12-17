"""Failure policy and cost gate shared by every LLM call.

Order (spec 1.1, ADR-0006): estimate and notify the cost (R7) -> up to 3 attempts with backoff
on the primary model -> secondary model -> fallback providers in order (Ollama, then Gemini,
ADR-0007) when there is no credit or the provider stays down -> educator review queue. Never
fail silently.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from linguabit.llm.client import LLMClient
from linguabit.llm.types import (
    CostEstimate,
    LLMError,
    LLMRequest,
    LLMResponse,
    LLMUnavailableError,
    NoCreditError,
    QueuedForReviewError,
)


class CostNotifier(Protocol):
    def notify(self, estimate: CostEstimate) -> None: ...


class ReviewQueue(Protocol):
    def enqueue(self, task: str, reason: str) -> None: ...


@dataclass
class RecordingNotifier:
    estimates: list[CostEstimate] = field(default_factory=list)

    def notify(self, estimate: CostEstimate) -> None:
        self.estimates.append(estimate)


@dataclass
class PrintNotifier:
    """Shows the estimate to the admin / CLI user before each call."""

    printer: Callable[[str], None] = print

    def notify(self, estimate: CostEstimate) -> None:
        self.printer(estimate.summary())


@dataclass
class MemoryReviewQueue:
    items: list[tuple[str, str]] = field(default_factory=list)

    def enqueue(self, task: str, reason: str) -> None:
        self.items.append((task, reason))


@dataclass
class FileReviewQueue:
    """JSONL queue. Stores only task name and failure reason: no learner content (R4)."""

    path: Path

    def enqueue(self, task: str, reason: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"at": datetime.now(UTC).isoformat(), "task": task, "reason": reason}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")


@dataclass
class ResilientLLM:
    primary: LLMClient
    notifier: CostNotifier
    review_queue: ReviewQueue
    secondary_model: str | None = None
    fallbacks: Sequence[LLMClient] = ()
    attempts: int = 3
    base_delay_s: float = 1.0
    sleep: Callable[[float], None] = time.sleep
    # Called before each backoff wait, so the person hears "já estou tentando de novo".
    on_retry: Callable[[], None] | None = None

    def _try(self, client: LLMClient, request: LLMRequest, model: str | None) -> LLMResponse:
        self.notifier.notify(client.estimate(request, model))
        last: LLMError = LLMUnavailableError("no attempt made")
        for attempt in range(self.attempts):
            try:
                return client.complete(request, model)
            except LLMUnavailableError as exc:
                last = exc
                if attempt < self.attempts - 1:
                    if self.on_retry is not None:
                        self.on_retry()
                    self.sleep(self.base_delay_s * (2**attempt))
        raise last

    def run(self, request: LLMRequest) -> LLMResponse:
        reasons: list[str] = []
        try:
            return self._try(self.primary, request, None)
        except NoCreditError:
            reasons.append("no_credit")
        except LLMError as exc:
            reasons.append(f"primary:{type(exc).__name__}")
            if self.secondary_model is not None:
                try:
                    return self._try(self.primary, request, self.secondary_model)
                except NoCreditError:
                    reasons.append("no_credit")
                except LLMError as exc2:
                    reasons.append(f"secondary:{type(exc2).__name__}")

        for fallback in self.fallbacks:
            try:
                return self._try(fallback, request, None)
            except LLMError as exc:
                reasons.append(f"{fallback.name}:{type(exc).__name__}")

        reason = ",".join(reasons)
        self.review_queue.enqueue(request.task, reason)
        raise QueuedForReviewError(reason)
