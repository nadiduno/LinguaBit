"""Local provider used when there is no API credit (ADR-0002). Talks to Ollama's HTTP API."""

from __future__ import annotations

from typing import Any

import httpx2

from linguabit.llm.types import CostEstimate, LLMRequest, LLMResponse, LLMUnavailableError

DEFAULT_OLLAMA_MODEL = "qwen3:8b"
# Rough characters-per-token ratio for a local estimate; Ollama has no count endpoint.
_CHARS_PER_TOKEN = 3


class OllamaClient:
    name = "ollama"

    def __init__(
        self,
        host: str = "http://localhost:11434",
        default_model: str = DEFAULT_OLLAMA_MODEL,
        http: httpx2.Client | None = None,
        timeout_s: float = 300.0,
        think: bool | None = None,
    ) -> None:
        self._http = http or httpx2.Client(base_url=host, timeout=timeout_s)
        self.default_model = default_model
        # None keeps the model default. False skips reasoning: much faster on CPU-only machines.
        self._think = think

    @staticmethod
    def _messages(request: LLMRequest) -> list[dict[str, str]]:
        system = f"{request.system_prefix}\n\n{request.system}"
        return [{"role": "system", "content": system}] + [
            {"role": m.role, "content": m.content} for m in request.messages
        ]

    def estimate(self, request: LLMRequest, model: str | None = None) -> CostEstimate:
        chars = sum(len(m["content"]) for m in self._messages(request))
        return CostEstimate(
            task=request.task,
            provider=self.name,
            model=model or self.default_model,
            input_tokens=chars // _CHARS_PER_TOKEN,
            max_output_tokens=request.max_tokens,
            usd_max=0.0,
        )

    def complete(self, request: LLMRequest, model: str | None = None) -> LLMResponse:
        model_id = model or self.default_model
        body: dict[str, Any] = {
            "model": model_id,
            "messages": self._messages(request),
            "stream": False,
            "options": {"num_predict": request.max_tokens},
        }
        if request.output_schema is not None:
            body["format"] = request.output_schema
        if self._think is not None:
            body["think"] = self._think
        try:
            resp = self._http.post("/api/chat", json=body)
            resp.raise_for_status()
        except httpx2.HTTPError as exc:
            raise LLMUnavailableError(f"ollama: {type(exc).__name__}") from exc
        data = resp.json()
        return LLMResponse(
            provider=self.name,
            model=model_id,
            text=data["message"]["content"],
            input_tokens=int(data.get("prompt_eval_count", 0)),
            output_tokens=int(data.get("eval_count", 0)),
            usd=0.0,
            stop_reason=data.get("done_reason"),
        )
