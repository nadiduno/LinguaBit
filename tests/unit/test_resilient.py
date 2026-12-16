from collections.abc import Sequence
from dataclasses import dataclass, field

import pytest

from linguabit.llm.resilient import MemoryReviewQueue, RecordingNotifier, ResilientLLM
from linguabit.llm.types import (
    ChatMessage,
    CostEstimate,
    LLMError,
    LLMRequest,
    LLMResponse,
    LLMUnavailableError,
    NoCreditError,
    QueuedForReviewError,
)

REQ = LLMRequest(
    task="welcome",
    system_prefix="persona",
    system="prompt",
    messages=[ChatMessage(role="user", content="oi")],
)


@dataclass
class FakeClient:
    name: str
    default_model: str
    script: Sequence[LLMError | str]
    calls: list[str] = field(default_factory=list)
    _step: int = 0

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        return CostEstimate(
            task=request.task,
            provider=self.name,
            model=model or self.default_model,
            input_tokens=10,
            max_output_tokens=request.max_tokens,
            usd_max=0.0,
        )

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        used = model or self.default_model
        self.calls.append(used)
        step = self.script[self._step]
        self._step += 1
        if isinstance(step, LLMError):
            raise step
        return LLMResponse(
            provider=self.name, model=used, text=step, input_tokens=1, output_tokens=1, usd=0.0
        )


def make(
    primary: FakeClient, local: FakeClient | None = None, gemini: FakeClient | None = None
) -> tuple[ResilientLLM, list[float]]:
    delays: list[float] = []
    llm = ResilientLLM(
        primary=primary,
        notifier=RecordingNotifier(),
        review_queue=MemoryReviewQueue(),
        secondary_model="sonnet",
        fallbacks=[c for c in (local, gemini) if c is not None],
        sleep=delays.append,
    )
    return llm, delays


def test_retries_with_backoff_then_succeeds() -> None:
    primary = FakeClient("anthropic", "haiku", [LLMUnavailableError(), LLMUnavailableError(), "ok"])
    llm, delays = make(primary)
    assert llm.run(REQ).text == "ok"
    assert delays == [1.0, 2.0]
    assert primary.calls == ["haiku"] * 3


def test_three_failures_then_secondary_model() -> None:
    primary = FakeClient("anthropic", "haiku", [LLMUnavailableError()] * 3 + ["ok"])
    llm, _ = make(primary)
    assert llm.run(REQ).model == "sonnet"


def test_no_credit_goes_straight_to_local() -> None:
    primary = FakeClient("anthropic", "haiku", [NoCreditError()])
    local = FakeClient("ollama", "qwen3:8b", ["local ok"])
    llm, _ = make(primary, local)
    response = llm.run(REQ)
    assert response.provider == "ollama"
    assert primary.calls == ["haiku"]  # secondary model skipped: same account, no credit


def test_everything_fails_goes_to_review_queue_never_silent() -> None:
    primary = FakeClient("anthropic", "haiku", [LLMUnavailableError()] * 6)
    local = FakeClient("ollama", "qwen3:8b", [LLMUnavailableError()] * 3)
    llm, _ = make(primary, local)
    with pytest.raises(QueuedForReviewError):
        llm.run(REQ)
    queue = llm.review_queue
    assert isinstance(queue, MemoryReviewQueue)
    assert queue.items and queue.items[0][0] == "welcome"


def test_ollama_fails_then_gemini() -> None:
    primary = FakeClient("anthropic", "haiku", [NoCreditError()])
    local = FakeClient("ollama", "qwen3:8b", [LLMUnavailableError()] * 3)
    gemini = FakeClient("gemini", "gemini-3.5-flash-lite", ["gemini ok"])
    llm, _ = make(primary, local, gemini)
    response = llm.run(REQ)
    assert response.provider == "gemini"
    assert len(local.calls) == 3  # Ollama gets its own retries before Gemini
    notifier = llm.notifier
    assert isinstance(notifier, RecordingNotifier)
    assert [e.provider for e in notifier.estimates] == ["anthropic", "ollama", "gemini"]


def test_review_queue_reason_names_every_provider() -> None:
    primary = FakeClient("anthropic", "haiku", [NoCreditError()])
    local = FakeClient("ollama", "qwen3:8b", [LLMUnavailableError()] * 3)
    gemini = FakeClient("gemini", "gemini-3.5-flash-lite", [LLMUnavailableError()] * 3)
    llm, _ = make(primary, local, gemini)
    with pytest.raises(QueuedForReviewError) as info:
        llm.run(REQ)
    assert "ollama:" in str(info.value) and "gemini:" in str(info.value)


def test_cost_is_notified_before_each_provider_attempt() -> None:
    primary = FakeClient("anthropic", "haiku", [NoCreditError()])
    local = FakeClient("ollama", "qwen3:8b", ["ok"])
    llm, _ = make(primary, local)
    llm.run(REQ)
    notifier = llm.notifier
    assert isinstance(notifier, RecordingNotifier)
    assert [e.provider for e in notifier.estimates] == ["anthropic", "ollama"]
