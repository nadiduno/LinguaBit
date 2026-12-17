"""Gemini API provider: last fallback, after Ollama (ADR-0006, ADR-0007).

Free tier by default (decision of 2026-12-17, ADR-0007): no cost, but Google may use prompts and
responses to improve its products and human reviewers may read them. Text reaches this client
already scrubbed of PII and sensitive attributes; ``build_llm`` warns the admin on every start.
REST via httpx2 (generateContent / countTokens, v1beta).
"""

from __future__ import annotations

from typing import Any

import httpx2

from linguabit.llm.pricing import GEMINI_FLASH_LITE, cost_usd
from linguabit.llm.types import (
    CostEstimate,
    LLMError,
    LLMRefusalError,
    LLMRequest,
    LLMResponse,
    LLMUnavailableError,
)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
_BLOCKED_FINISH = {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"}


class GeminiConfigError(LLMError):
    """Invalid key, permission or request: not retryable."""


class GeminiClient:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        default_model: str = GEMINI_FLASH_LITE,
        http: httpx2.Client | None = None,
        timeout_s: float = 120.0,
        set_thinking_level: bool = True,
        free_tier: bool = False,
    ) -> None:
        if not api_key:
            raise GeminiConfigError("missing GEMINI_API_KEY")
        self._http = http or httpx2.Client(base_url=GEMINI_BASE_URL, timeout=timeout_s)
        self._headers = {"x-goog-api-key": api_key}
        self.default_model = default_model
        self._set_thinking_level = set_thinking_level
        self.free_tier = free_tier

    def _cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        return 0.0 if self.free_tier else cost_usd(model, input_tokens, output_tokens)

    def _body(self, request: LLMRequest) -> dict[str, Any]:
        config: dict[str, Any] = {"maxOutputTokens": request.max_tokens}
        if request.output_schema is not None:
            config["responseMimeType"] = "application/json"
            config["responseJsonSchema"] = request.output_schema
        if self._set_thinking_level:
            # Same effort knob as Claude: low -> LOW (Gemini 3+ thinkingLevel).
            config["thinkingConfig"] = {"thinkingLevel": request.effort.upper()}
        return {
            "systemInstruction": {
                "parts": [{"text": f"{request.system_prefix}\n\n{request.system}"}]
            },
            "contents": [
                {
                    "role": "model" if m.role == "assistant" else "user",
                    "parts": [{"text": m.content}],
                }
                for m in request.messages
            ],
            "generationConfig": config,
        }

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = self._http.post(path, json=body, headers=self._headers)
        except httpx2.HTTPError as exc:
            raise LLMUnavailableError(f"gemini: {type(exc).__name__}") from exc
        if resp.status_code == 429 or resp.status_code >= 500:
            raise LLMUnavailableError(f"gemini: {resp.status_code}")
        if resp.status_code >= 400:
            raise GeminiConfigError(f"gemini: {resp.status_code}")
        data: dict[str, Any] = resp.json()
        return data

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        model_id = model or self.default_model
        body = {"generateContentRequest": {"model": f"models/{model_id}", **self._body(request)}}
        data = self._post(f"/models/{model_id}:countTokens", body)
        tokens = int(data.get("totalTokens", 0))
        return CostEstimate(
            task=request.task,
            provider=self.name,
            model=model_id,
            input_tokens=tokens,
            max_output_tokens=request.max_tokens,
            usd_max=self._cost(model_id, tokens, request.max_tokens),
        )

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        model_id = model or self.default_model
        data = self._post(f"/models/{model_id}:generateContent", self._body(request))
        if data.get("promptFeedback", {}).get("blockReason"):
            raise LLMRefusalError(request.task)
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMRefusalError(request.task)
        candidate = candidates[0]
        finish = candidate.get("finishReason")
        if finish in _BLOCKED_FINISH:
            raise LLMRefusalError(request.task)
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        usage = data.get("usageMetadata", {})
        input_tokens = int(usage.get("promptTokenCount", 0))
        # Thinking tokens are billed as output.
        output_tokens = int(usage.get("candidatesTokenCount", 0)) + int(
            usage.get("thoughtsTokenCount", 0)
        )
        return LLMResponse(
            provider=self.name,
            model=model_id,
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            usd=self._cost(model_id, input_tokens, output_tokens),
            stop_reason=finish,
        )
