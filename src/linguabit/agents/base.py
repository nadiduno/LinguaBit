"""Shared machinery for content agents (D5, D6, R4, R6, R9).

Every agent: persona prefix + Markdown prompt, Pydantic input/output, allowed tools and a
failure policy. External text is sanitized, scrubbed and wrapped before the LLM; output is
validated, placeholders are restored and the tone is checked.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from linguabit.data_files import REPO_ROOT
from linguabit.llm.resilient import ResilientLLM
from linguabit.llm.types import ChatMessage, Effort, LLMError, LLMRequest
from linguabit.safety.injection import sanitize, wrap_external
from linguabit.safety.pii import InventedPlaceholderError, PiiMap, restore, scrub

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PERSONA_PATH = REPO_ROOT / "brain" / "persona-base.md"

# Messages from brain/INCLUSIVE_LANGUAGE_GUIDE.md: never fail silently.
FAILURE_MESSAGE = (
    "Não consegui responder agora. Guardei sua mensagem e uma pessoa da equipe vai olhar. "
    "Você pode tentar de novo mais tarde."
)

LANGUAGE_NAMES: dict[str, str] = {
    "pt": "português",
    "es": "espanhol",
    "ar": "árabe",
    "ht": "crioulo haitiano",
    "fr": "francês",
    "en": "inglês",
}

_BANNED_TONE = re.compile(r"(?i)\bvocê errou\b|\bestá errad[oa]\b|\bresposta errada\b")

In = TypeVar("In", bound=BaseModel)
Out = TypeVar("Out", bound=BaseModel)


class AgentFailure(Exception):
    """Raised when an agent cannot produce a valid answer. ``user_message`` is safe to show."""

    def __init__(self, reason: str, user_message: str = FAILURE_MESSAGE) -> None:
        super().__init__(reason)
        self.user_message = user_message


@cache
def load_persona() -> str:
    lines = PERSONA_PATH.read_text(encoding="utf-8").splitlines()
    body = [ln for ln in lines if not ln.startswith(">") and not ln.startswith("# ")]
    return "\n".join(body).strip()


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def tone_issues(text: str) -> list[str]:
    return [m.group(0) for m in _BANNED_TONE.finditer(text)]


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return []


def _restore_obj(obj: Any, pii_map: PiiMap) -> Any:
    if isinstance(obj, str):
        return restore(obj, pii_map)
    if isinstance(obj, dict):
        return {k: _restore_obj(v, pii_map) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_restore_obj(v, pii_map) for v in obj]
    return obj


@dataclass
class AgentContext:
    llm: ResilientLLM
    known_names: tuple[str, ...] = ()
    security_events: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AgentSpec(Generic[In, Out]):
    name: str
    input_model: type[In]
    output_model: type[Out]
    external_fields: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    max_tokens: int = 4096
    effort: Effort = "low"
    postprocess: Callable[[Out], Out] | None = None

    def __post_init__(self) -> None:
        if self.external_fields and self.allowed_tools:
            raise ValueError(f"{self.name}: agents that read external text get no tools (R6)")


def run_agent(spec: AgentSpec[In, Out], payload: In, ctx: AgentContext) -> Out:
    data = payload.model_dump(mode="json")
    pii_map = PiiMap()
    for name in spec.external_fields:
        result = sanitize(str(data[name]))
        ctx.security_events.extend(f"{spec.name}:{e}" for e in result.events)
        clean, pii_map = scrub(result.text, ctx.known_names, pii_map)
        data[name] = wrap_external(clean)

    request = LLMRequest(
        task=spec.name,
        system_prefix=load_persona(),
        system=load_prompt(spec.name),
        messages=[ChatMessage(role="user", content=json.dumps(data, ensure_ascii=False))],
        max_tokens=spec.max_tokens,
        effort=spec.effort,
        output_schema=spec.output_model.model_json_schema(),
    )
    try:
        response = ctx.llm.run(request)
        raw = json.loads(response.text)
        output = spec.output_model.model_validate(_restore_obj(raw, pii_map))
    except LLMError as exc:
        raise AgentFailure(f"llm:{type(exc).__name__}") from exc
    except (json.JSONDecodeError, ValidationError) as exc:
        raise AgentFailure("invalid_output") from exc
    except InventedPlaceholderError as exc:
        raise AgentFailure("invented_placeholder") from exc

    if spec.postprocess is not None:
        output = spec.postprocess(output)
    issues = [i for s in _strings(output.model_dump(mode="json")) for i in tone_issues(s)]
    if issues:
        raise AgentFailure("tone_violation")
    return output
