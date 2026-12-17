"""Claude provider (default). Haiku 5.5 by default, Sonnet 5.5 as secondary (ADR-0002)."""

from __future__ import annotations

from typing import Any

import anthropic

from linguabit.llm.pricing import HAIKU, cost_usd
from linguabit.llm.types import (
    CostEstimate,
    LLMRefusalError,
    LLMRequest,
    LLMResponse,
    LLMUnavailableError,
    NoCreditError,
)


class AnthropicClient:
    name = "anthropic"

    def __init__(
        self,
        sdk: anthropic.Anthropic | None = None,
        default_model: str = HAIKU,
        api_key: str | None = None,
    ) -> None:
        # max_retries=0: the provider-neutral failure policy (ResilientLLM) owns retries,
        # so attempts are not multiplied by the SDK's own retries. api_key comes from .env
        # (load_env does not touch os.environ); None lets the SDK read ANTHROPIC_API_KEY itself.
        self._sdk = sdk or anthropic.Anthropic(api_key=api_key, max_retries=0)
        self.default_model = default_model

    @staticmethod
    def _system(request: LLMRequest) -> list[dict[str, Any]]:
        return [
            {
                "type": "text",
                "text": request.system_prefix,
                "cache_control": {"type": "ephemeral"},
            },
            {"type": "text", "text": request.system},
        ]

    @staticmethod
    def _messages(request: LLMRequest) -> list[dict[str, Any]]:
        return [{"role": m.role, "content": m.content} for m in request.messages]

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        model_id = model or request.model or self.default_model
        try:
            counted = self._sdk.messages.count_tokens(
                model=model_id,
                system=self._system(request),  # type: ignore[arg-type]
                messages=self._messages(request),  # type: ignore[arg-type]
            )
        except anthropic.PaymentRequiredError as exc:
            raise NoCreditError(str(exc.status_code)) from exc
        except (anthropic.APIConnectionError, anthropic.InternalServerError) as exc:
            raise LLMUnavailableError(type(exc).__name__) from exc
        return CostEstimate(
            task=request.task,
            provider=self.name,
            model=model_id,
            input_tokens=counted.input_tokens,
            max_output_tokens=request.max_tokens,
            usd_max=cost_usd(model_id, counted.input_tokens, request.max_tokens),
        )

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        model_id = model or request.model or self.default_model
        output_config: dict[str, Any] = {"effort": request.effort}
        if request.output_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": request.output_schema}
        try:
            # Plain dicts match the SDK's TypedDict params at runtime; mypy cannot narrow them.
            message = self._sdk.messages.create(  # type: ignore[call-overload]
                model=model_id,
                max_tokens=request.max_tokens,
                system=self._system(request),
                messages=self._messages(request),
                output_config=output_config,
            )
        except anthropic.PaymentRequiredError as exc:
            raise NoCreditError(str(exc.status_code)) from exc
        except anthropic.RateLimitError as exc:
            raise LLMUnavailableError("rate_limit") from exc
        except anthropic.InternalServerError as exc:
            raise LLMUnavailableError(f"server_{exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMUnavailableError("connection") from exc

        if message.stop_reason == "refusal":
            raise LLMRefusalError(request.task)
        text = "".join(block.text for block in message.content if block.type == "text")
        usage = message.usage
        return LLMResponse(
            provider=self.name,
            model=model_id,
            text=text,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            usd=cost_usd(model_id, usage.input_tokens, usage.output_tokens),
            stop_reason=message.stop_reason,
        )
