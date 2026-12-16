"""The four language agents (Phase 1): welcome, correction, conversation, neurolearning."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from linguabit.agents.base import AgentContext, AgentSpec, run_agent
from linguabit.pedagogy.error_log import ErrorLog

LanguageCode = Literal["pt", "es", "ar", "ht", "fr", "en"]
MAX_CORRECTIONS = 2


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- welcome (acolhimento) -------------------------------------------------------------
class WelcomeInput(_Model):
    message: str
    native_language: LanguageCode


class WelcomeOutput(_Model):
    reply: str = Field(description="Acolhimento em pt-BR simples, com apoio na língua materna")
    asks_to_continue: bool = Field(description="Pergunta se a pessoa quer continuar agora")
    next_step: str


WELCOME = AgentSpec(
    name="welcome",
    input_model=WelcomeInput,
    output_model=WelcomeOutput,
    external_fields=("message",),
)


# --- correction --------------------------------------------------------------------------
class Correction(_Model):
    original: str
    suggestion: str
    explanation: str = Field(description="Explicação curta, na língua materna se possível")
    category: str = Field(description="Categoria curta do erro, por exemplo 'conjugacao'")


class CorrectionInput(_Model):
    message: str
    native_language: LanguageCode
    target_language: Literal["pt", "en"] = "pt"


class CorrectionOutput(_Model):
    acknowledgement: str = Field(description="Algo concreto que a pessoa acertou")
    corrections: list[Correction]
    explanation_language: LanguageCode
    used_fallback_language: bool = Field(
        description="true se não houve segurança na língua materna e a explicação saiu em pt-BR"
    )
    next_step: str
    extra_error_categories: list[str] = Field(
        description="Categorias de outros erros não mostrados ao estudante"
    )


def _keep_two(output: CorrectionOutput) -> CorrectionOutput:
    if len(output.corrections) <= MAX_CORRECTIONS:
        return output
    hidden = [c.category for c in output.corrections[MAX_CORRECTIONS:]]
    return output.model_copy(
        update={
            "corrections": output.corrections[:MAX_CORRECTIONS],
            "extra_error_categories": [*output.extra_error_categories, *hidden],
        }
    )


CORRECTION = AgentSpec(
    name="correction",
    input_model=CorrectionInput,
    output_model=CorrectionOutput,
    external_fields=("message",),
    postprocess=_keep_two,
)


# --- conversation ------------------------------------------------------------------------
class ConversationInput(_Model):
    message: str
    native_language: LanguageCode
    topic: str
    level: Literal["A1", "A2", "B1", "B2"]


class ConversationOutput(_Model):
    reply: str
    follow_up_question: str


CONVERSATION = AgentSpec(
    name="conversation",
    input_model=ConversationInput,
    output_model=ConversationOutput,
    external_fields=("message",),
)


# --- neurolearning -----------------------------------------------------------------------
class ErrorCount(_Model):
    category: str
    count: int


class NeurolearningInput(_Model):
    recurring_errors: list[ErrorCount]
    native_language: LanguageCode
    level: Literal["A1", "A2", "B1", "B2"]


class Exercise(_Model):
    prompt: str
    expected_answer: str


class NeurolearningOutput(_Model):
    intro: str
    exercises: list[Exercise] = Field(description="No máximo 5 itens curtos")
    review_tip: str


def _keep_five(output: NeurolearningOutput) -> NeurolearningOutput:
    return output.model_copy(update={"exercises": output.exercises[:5]})


NEUROLEARNING = AgentSpec(
    name="neurolearning",
    input_model=NeurolearningInput,
    output_model=NeurolearningOutput,
    postprocess=_keep_five,
)


# --- entry points ------------------------------------------------------------------------
def welcome(payload: WelcomeInput, ctx: AgentContext) -> WelcomeOutput:
    return run_agent(WELCOME, payload, ctx)


def correct(
    payload: CorrectionInput, ctx: AgentContext, error_log: ErrorLog, learner: str
) -> CorrectionOutput:
    output = run_agent(CORRECTION, payload, ctx)
    error_log.record(
        learner,
        [c.category for c in output.corrections] + output.extra_error_categories,
    )
    return output


def converse(payload: ConversationInput, ctx: AgentContext) -> ConversationOutput:
    return run_agent(CONVERSATION, payload, ctx)


def exercises(
    ctx: AgentContext, error_log: ErrorLog, learner: str, native_language: LanguageCode, level: str
) -> NeurolearningOutput:
    recurring = [ErrorCount(category=c, count=n) for c, n in error_log.top(learner, 3)]
    payload = NeurolearningInput.model_validate(
        {"recurring_errors": recurring, "native_language": native_language, "level": level}
    )
    return run_agent(NEUROLEARNING, payload, ctx)
