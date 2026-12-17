"""Model prices in USD per million tokens (ADR-0002, checked 2026-12-15)."""

from __future__ import annotations

from dataclasses import dataclass

HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"
# Gemini paid-tier price, checked 2026-12-16 (ADR-0006). Output includes thinking tokens.
# The free tier (default, ADR-0007) costs nothing; GeminiClient reports US$ 0 then.
GEMINI_FLASH_LITE = "gemini-3.5-flash-lite"

HAIKU_LONG_PROMPT_THRESHOLD = 100_000


@dataclass(frozen=True)
class Price:
    input: float
    output: float


_PRICES: dict[str, tuple[Price, Price | None]] = {
    # (price for prompts <= threshold, price above threshold or None if flat)
    HAIKU: (Price(0.10, 0.50), Price(0.50, 2.50)),
    SONNET: (Price(2.00, 10.00), None),
    GEMINI_FLASH_LITE: (Price(0.30, 2.50), None),
}


class UnknownModelPriceError(KeyError):
    pass


def price_for(model: str, input_tokens: int) -> Price:
    try:
        base, long_prompt = _PRICES[model]
    except KeyError as exc:
        raise UnknownModelPriceError(model) from exc
    if long_prompt is not None and input_tokens > HAIKU_LONG_PROMPT_THRESHOLD:
        return long_prompt
    return base


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = price_for(model, input_tokens)
    return (input_tokens * price.input + output_tokens * price.output) / 1_000_000
