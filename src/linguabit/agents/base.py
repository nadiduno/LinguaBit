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
from typing import Any

from pydantic import BaseModel, ValidationError

from linguabit.data_files import REPO_ROOT
from linguabit.llm.resilient import ResilientLLM
from linguabit.llm.types import ChatMessage, Effort, LLMError, LLMRequest
from linguabit.safety.injection import sanitize, wrap_external
from linguabit.safety.pii import (
    SENSITIVE_TERMS,
    InventedPlaceholderError,
    PiiMap,
    check_placeholders,
    restore,
    scrub,
)

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
PERSONA_PATH = REPO_ROOT / "brain" / "persona-base.md"

# Messages from brain/INCLUSIVE_LANGUAGE_GUIDE.md: never fail silently.
FAILURE_MESSAGE = (
    "Não consegui responder agora. Avisei a equipe do LinguaBit para olhar o que aconteceu. "
    "Você pode tentar de novo daqui a pouco."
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

# Appended to every agent prompt (R4, R5). Added after a live run where a local model turned
# [[SENSIVEL_1]] into "SENSIVEL_1" and then invented and asked about a health problem.
PRIVACY_RULES = (
    "Regras de privacidade (obrigatórias): marcadores entre colchetes duplos, como [[NOME_1]] ou "
    "[[SENSIVEL_1]], escondem dados pessoais. Nunca comente, pergunte ou tente adivinhar o que há "
    "neles. Se precisar citar o trecho, copie o marcador exatamente, com os colchetes. "
    "Nunca fale de religião, saúde, deficiência, origem étnica, orientação sexual ou "
    "identidade de gênero."
)

# Placeholder names without their brackets: the model mangled one and it cannot be restored.
_LEAKED_PLACEHOLDER = re.compile(
    r"(?<!\[\[)\b(?:NOME|DOC|EMAIL|TEL|END|NASC|LINK|SENSIVEL|LIT)_\d+\b(?!\]\])"
)

# R5 for agents that talk to learners: never bring up protected attributes, health included.
# Kept apart from SENSITIVE_TERMS because career text may legitimately say "agente de saúde".
_SENSITIVE_OUTPUT = re.compile(
    r"(?i)\b(?:"
    + "|".join(
        re.escape(t)
        for t in (
            *SENSITIVE_TERMS,
            "saúde",
            "salud",
            "santé",
            "doença",
            "doente",
            "enfermedad",
            "maladie",
            "religios",
        )
    )
    + r")\w*"
)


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


def mentions_sensitive(text: str) -> bool:
    """True if the text brings up a protected attribute, health included (R5)."""
    return _SENSITIVE_OUTPUT.search(text) is not None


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
    # Personal values masked in this context's calls, for callers that send replies onward
    # (text to speech): kept in memory only, never logged or stored.
    personal_values: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AgentSpec[In: BaseModel, Out: BaseModel]:
    name: str
    input_model: type[In]
    output_model: type[Out]
    external_fields: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    max_tokens: int = 4096
    effort: Effort = "low"
    postprocess: Callable[[Out], Out] | None = None
    # Pedagogical checks on a well-formed answer; any issue sends it to the review queue.
    quality_check: Callable[[In, Out], list[str]] | None = None
    # Learner-facing agents must never raise protected attributes (R5).
    block_sensitive_output: bool = True

    def __post_init__(self) -> None:
        if self.external_fields and self.allowed_tools:
            raise ValueError(f"{self.name}: agents that read external text get no tools (R6)")


def run_agent[In: BaseModel, Out: BaseModel](
    spec: AgentSpec[In, Out],
    payload: In,
    ctx: AgentContext,
    prescrubbed: PiiMap | None = None,
) -> Out:
    """``prescrubbed``: the external fields were already scrubbed with this map (a pipeline
    that keeps one map for the whole run). They are then only sanitized and wrapped, and the
    output keeps the placeholders, checked against that map, for the caller to restore."""
    data = payload.model_dump(mode="json")
    pii_map = prescrubbed or PiiMap()
    for name in spec.external_fields:
        if data.get(name) is None:
            continue
        result = sanitize(str(data[name]))
        ctx.security_events.extend(f"{spec.name}:{e}" for e in result.events)
        clean = result.text
        if prescrubbed is None:
            clean, pii_map = scrub(clean, ctx.known_names, pii_map)
        data[name] = wrap_external(clean)

    request = LLMRequest(
        task=spec.name,
        system_prefix=load_persona(),
        system=f"{load_prompt(spec.name)}\n\n{PRIVACY_RULES}",
        messages=[ChatMessage(role="user", content=json.dumps(data, ensure_ascii=False))],
        max_tokens=spec.max_tokens,
        effort=spec.effort,
        output_schema=spec.output_model.model_json_schema(),
    )
    try:
        response = ctx.llm.run(request)
        raw = json.loads(response.text)
        if prescrubbed is None:
            ctx.personal_values.extend(pii_map.entries.values())
            raw = _restore_obj(raw, pii_map)
        else:
            for text in _strings(raw):
                check_placeholders(text, pii_map)
        output = spec.output_model.model_validate(raw)
    except LLMError as exc:
        raise AgentFailure(f"llm:{type(exc).__name__}") from exc
    except (json.JSONDecodeError, ValidationError) as exc:
        raise AgentFailure("invalid_output") from exc
    except InventedPlaceholderError as exc:
        raise AgentFailure("invented_placeholder") from exc

    if spec.postprocess is not None:
        output = spec.postprocess(output)
    texts = _strings(output.model_dump(mode="json"))
    issues = [i for s in texts for i in tone_issues(s)]
    if issues:
        raise AgentFailure("tone_violation")
    problems: list[str] = []
    if any(_LEAKED_PLACEHOLDER.search(s) for s in texts):
        problems.append("placeholder_leak")
    if spec.block_sensitive_output and any(_SENSITIVE_OUTPUT.search(s) for s in texts):
        problems.append("sensitive_attribute")
    if spec.quality_check is not None:
        problems.extend(spec.quality_check(payload, output))
    if problems:
        reason = "quality:" + ",".join(problems)
        ctx.llm.review_queue.enqueue(spec.name, reason)  # never silent: educator reviews
        raise AgentFailure(reason)
    return output
