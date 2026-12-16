import pytest

from linguabit.llm.pricing import HAIKU, SONNET, UnknownModelPriceError, cost_usd


def test_haiku_short_prompt_price() -> None:
    assert cost_usd(HAIKU, 100_000, 1_000_000) == pytest.approx(0.01 + 0.50)


def test_haiku_long_prompt_uses_higher_tier() -> None:
    assert cost_usd(HAIKU, 200_000, 0) == pytest.approx(200_000 * 0.50 / 1_000_000)


def test_sonnet_is_flat() -> None:
    assert cost_usd(SONNET, 200_000, 10_000) == pytest.approx(0.4 + 0.1)


def test_typical_resume_cost_with_haiku_is_about_one_cent() -> None:
    assert cost_usd(HAIKU, 67_000, 12_500) == pytest.approx(0.01295)


def test_unknown_model_is_an_error() -> None:
    with pytest.raises(UnknownModelPriceError):
        cost_usd("claude-unknown", 1, 1)
