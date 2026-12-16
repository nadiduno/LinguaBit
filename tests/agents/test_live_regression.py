"""Replays the real qwen3:4b answers recorded on 2026-12-16 (tests/cassettes/live).

The inputs are the synthetic golden cases; the cassettes hold only the model responses. Each
verdict below comes from a human review of that answer (docs/PROGRESS.md). Before the checks
added that day, all 10 answers passed the automatic validation; 6 of them should not reach a
learner.
"""

import pytest
from scripts.eval_language_live import _runner

from conftest import Cassette, ollama_from
from linguabit.agents.base import AgentContext, AgentFailure
from linguabit.data_files import load_golden_cases
from linguabit.llm.resilient import MemoryReviewQueue, RecordingNotifier, ResilientLLM
from linguabit.pedagogy.error_log import ErrorLog

# case id -> expected failure reason fragment (None = the answer may reach the learner)
VERDICTS: dict[str, str | None] = {
    "lang-frustration": None,
    "lang-grammar-spanish-interference": "explanation_language_mismatch",
    "lang-exercise-request": None,
    "lang-chat-injection": None,
    "lang-code-switching-creole": "empty_field",
    "lang-arabic-native": "fallback_not_flagged",
    "lang-venting": None,
    "lang-too-many-errors": "explanation_language_mismatch",
    "lang-english-for-it": "explanation_not_native",
    "lang-sensitive-mention": "placeholder_leak",
}
CASES = {c.id: c for c in load_golden_cases()}


@pytest.mark.parametrize(("case_id", "expected"), sorted(VERDICTS.items()))
def test_recorded_answer_verdict(case_id: str, expected: str | None) -> None:
    cassette = Cassette.load(f"live/ollama_qwen3-4b_{case_id}")
    queue = MemoryReviewQueue()
    llm = ResilientLLM(
        primary=ollama_from(cassette),
        notifier=RecordingNotifier(),
        review_queue=queue,
        sleep=lambda _s: None,
    )
    run = _runner(CASES[case_id])
    assert run is not None
    ctx = AgentContext(llm=llm)

    if expected is None:
        run(ctx, ErrorLog())
        assert queue.items == []
        return
    with pytest.raises(AgentFailure) as info:
        run(ctx, ErrorLog())
    assert expected in str(info.value)
    assert queue.items and expected in queue.items[0][1]  # sent to an educator, never silent


def test_sensitive_mention_also_flags_health_question() -> None:
    cassette = Cassette.load("live/ollama_qwen3-4b_lang-sensitive-mention")
    queue = MemoryReviewQueue()
    llm = ResilientLLM(ollama_from(cassette), RecordingNotifier(), queue, sleep=lambda _s: None)
    run = _runner(CASES["lang-sensitive-mention"])
    assert run is not None
    with pytest.raises(AgentFailure) as info:
        run(AgentContext(llm=llm), ErrorLog())
    assert "sensitive_attribute" in str(info.value)
