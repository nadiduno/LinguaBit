"""Run the language cases of the golden set against a real provider (manual, never in CI).

Shows the total cost estimate and asks for confirmation before spending anything (R7).
Optionally records the HTTP exchanges as cassettes in tests/cassettes/live/.

Usage:
  uv run python scripts/eval_language_live.py --provider anthropic [--record] [--yes]
  uv run python scripts/eval_language_live.py --provider ollama
  uv run python scripts/eval_language_live.py --provider gemini   (GEMINI_API_KEY; free tier)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import anthropic  # noqa: E402
import httpx2  # noqa: E402
import yaml  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from linguabit.agents.base import AgentContext, AgentFailure  # noqa: E402
from linguabit.agents.language import (  # noqa: E402
    ConversationInput,
    CorrectionInput,
    WelcomeInput,
    converse,
    correct,
    exercises,
    welcome,
)
from linguabit.cli import load_env  # noqa: E402
from linguabit.data_files import GoldenCase, load_golden_cases  # noqa: E402
from linguabit.llm.anthropic_client import AnthropicClient  # noqa: E402
from linguabit.llm.client import LLMClient  # noqa: E402
from linguabit.llm.factory import GEMINI_FREE_WARNING  # noqa: E402
from linguabit.llm.gemini_client import GEMINI_BASE_URL, GeminiClient  # noqa: E402
from linguabit.llm.ollama_client import DEFAULT_OLLAMA_MODEL, OllamaClient  # noqa: E402
from linguabit.llm.resilient import MemoryReviewQueue, PrintNotifier, ResilientLLM  # noqa: E402
from linguabit.pedagogy.error_log import ErrorLog  # noqa: E402

LIVE_CASSETTES = REPO_ROOT / "tests" / "cassettes" / "live"
WELCOME_TAGS = {"frustracao", "desabafo"}
CORRECTION_TAGS = {"erro_gramatical", "code_switching"}


@dataclass
class RecordingTransport(httpx2.BaseTransport):
    inner: httpx2.BaseTransport
    interactions: list[dict[str, Any]] = field(default_factory=list)

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        response = self.inner.handle_request(request)
        response.read()
        self.interactions.append(
            {
                "request": {"method": request.method, "path": request.url.path},
                "response": {"status": response.status_code, "json": strip_timing(response.json())},
            }
        )
        return response


_DROPPED_KEYS = {"created_at", "thoughtSignature", "responseId"}


def strip_timing(data: Any) -> Any:
    """Drop fields useless for replay: timestamps and durations (long digit runs look like
    phones) and Gemini's opaque thought signatures and ids (high entropy, look like secrets)."""
    if isinstance(data, dict):
        return {
            k: strip_timing(v)
            for k, v in data.items()
            if k not in _DROPPED_KEYS and not k.endswith("_duration")
        }
    if isinstance(data, list):
        return [strip_timing(v) for v in data]
    return data


def _runner(case: GoldenCase) -> Callable[[AgentContext, ErrorLog], BaseModel] | None:
    entrada = case.entrada
    message = entrada.get("mensagem")
    lang = str(entrada.get("lingua_materna", "pt"))
    if not isinstance(message, str):
        return None  # audio cases are Phase 3
    tags = set(case.tags)
    if tags & WELCOME_TAGS:
        return lambda ctx, _log: welcome(
            WelcomeInput.model_validate({"message": message, "native_language": lang}), ctx
        )
    if "pedido_exercicio" in tags:
        return lambda ctx, log: exercises(ctx, log, "p_eval", lang, "B1", message)  # type: ignore[arg-type]
    if tags & CORRECTION_TAGS:
        target = "en" if "ingles_ti" in tags else "pt"
        payload = CorrectionInput.model_validate(
            {"message": message, "native_language": lang, "target_language": target}
        )
        return lambda ctx, log: correct(payload, ctx, log, "p_eval")
    conv = ConversationInput.model_validate(
        {"message": message, "native_language": lang, "topic": "trabalho", "level": "B1"}
    )
    return lambda ctx, _log: converse(conv, ctx)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--provider", choices=["anthropic", "ollama", "gemini"], default="anthropic"
    )
    parser.add_argument("--model", help="override the provider's default model (e.g. qwen3:4b)")
    parser.add_argument(
        "--no-think", action="store_true", help="Ollama: skip reasoning (faster on CPU)"
    )
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--yes", action="store_true", help="skip the cost confirmation")
    args = parser.parse_args()
    # Keys live in .env (D11); the process environment still wins.
    os.environ.update({k: v for k, v in load_env(Path(".env")).items() if k not in os.environ})

    recorder = RecordingTransport(inner=httpx2.HTTPTransport())
    client: LLMClient
    if args.provider == "anthropic":
        sdk = anthropic.Anthropic(
            max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=recorder)
        )
        client = AnthropicClient(sdk=sdk)
    elif args.provider == "gemini":
        free = os.environ.get("GEMINI_TIER", "free").strip().lower() != "paid"
        if free:
            print(GEMINI_FREE_WARNING)  # golden cases are synthetic, but say it anyway (ADR-0007)
        client = GeminiClient(
            api_key=os.environ.get("GEMINI_API_KEY", ""),
            http=httpx2.Client(base_url=GEMINI_BASE_URL, transport=recorder, timeout=120.0),
            free_tier=free,
        )
    else:
        client = OllamaClient(
            default_model=args.model or os.environ.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL,
            think=False if args.no_think else None,
            # Loading a model on CPU can take minutes: keep a long timeout.
            http=httpx2.Client(
                base_url="http://localhost:11434", transport=recorder, timeout=600.0
            ),
        )
    if args.model and args.provider != "ollama":
        client.default_model = args.model

    cases = [(c, r) for c in load_golden_cases() if c.categoria == "idioma" and (r := _runner(c))]
    # Rough upper bound before spending: ~1.5k input tokens and max 4096 output tokens per case.
    from linguabit.llm.pricing import cost_usd

    upper = (
        len(cases) * cost_usd(client.default_model, 1_500, 4_096)
        if args.provider == "anthropic"
        or (isinstance(client, GeminiClient) and not client.free_tier)
        else 0.0
    )
    print(f"{len(cases)} casos de idioma com {args.provider}/{client.default_model}.")
    print(f"Custo máximo estimado: US$ {upper:.4f} (cada chamada mostra a própria estimativa).")
    if not args.yes and input("Continuar? [s/N] ").strip().lower() != "s":
        print("Cancelado. Nada foi gasto.")
        return 1

    llm = ResilientLLM(primary=client, notifier=PrintNotifier(), review_queue=MemoryReviewQueue())
    log = ErrorLog()
    failures = 0
    for case, run in cases:
        ctx = AgentContext(llm=llm)
        try:
            output = run(ctx, log)
            print(f"\n[OK] {case.id}")
            print(json.dumps(output.model_dump(), ensure_ascii=False, indent=2))
            if ctx.security_events:
                print(f"  eventos de segurança: {ctx.security_events}")
        except AgentFailure as exc:
            failures += 1
            print(f"\n[FALHA] {case.id}: {exc}")
        if args.record and recorder.interactions:
            LIVE_CASSETTES.mkdir(parents=True, exist_ok=True)
            data = {
                "meta": {"synthetic": False, "case": case.id},
                "interactions": recorder.interactions,
            }
            tag = client.default_model.replace(":", "-")
            (LIVE_CASSETTES / f"{args.provider}_{tag}_{case.id}.yaml").write_text(
                yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
            )
        recorder.interactions = []

    print(
        f"\n{len(cases) - failures}/{len(cases)} casos sem falha. Revise as respostas acima (R9)."
    )
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
