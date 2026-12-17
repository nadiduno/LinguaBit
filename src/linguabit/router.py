"""Message router in code, not an LLM supervisor (D3, spec 1.3).

Decides the learner's intent and which agent answers. A frustration or venting signal always goes
to the welcome agent before any correction (R9). Language detection is a heuristic over the
message; the learner's profile language wins when the message is unclear.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from linguabit.agents.langcheck import guess_language
from linguabit.career.text import fold

Intent = Literal["practice", "question", "vent", "exercise", "cv", "delete_data"]
AgentName = Literal["welcome", "correction", "conversation", "neurolearning", "cv", "delete_data"]


def _any(*patterns: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z])(?:" + "|".join(patterns) + r")", re.IGNORECASE)


# Patterns run on folded text (lowercase, no accents), so they are written without accents.
_FRUSTRATION = _any(
    r"nao consigo",
    r"no consigo",
    r"nunca vou",
    r"nunca voy",
    r"sou (?:muy |muito |tao )?burr[oa]",
    r"soy (?:muy )?(?:burr[oa]|tont[oa])",
    r"desist",
    r"nao sei nada",
    r"no se nada",
    r"cansad[oa] de",
    r"vergonha",
    r"verguenza",
    r"je n'y arrive pas",
    r"i can'?t do (?:it|this)",
    r"i give up",
)
_VENT = _any(
    r"dia (?:muy |muito |tao )?dific",
    r"(?:me |comigo).{0,30}grit",
    r"grit\w* comigo",
    r"estou triste",
    r"estoy triste",
    r"chorei",
    r"llore",
    r"me humilh",
    r"preconceito",
    r"discrimin",
    r"saudade",
    r"to (?:muito )?mal",
)
_EXERCISE = _any(r"exercici", r"ejercici", r"exercice", r"exercise", r"atividade pra treinar")
_CV = _any(r"curriculo", r"curriculum", r"\bcv\b", r"resume", r"vaga de emprego", r"vaga\b")
_DELETE = _any(
    r"apagar (?:meus|os meus|todos os meus) dados",
    r"apaga(?:r)? tudo",
    r"borrar mis datos",
    r"supprimer mes donnees",
    r"delete my data",
)
_QUESTION = re.compile(r"\?\s*$|^(?:como|qual|quando|onde|por que|porque|pode|posso)\b")


class Route(BaseModel):
    model_config = ConfigDict(frozen=True)

    intent: Intent
    agent: AgentName
    native_language: str
    frustration: bool = False


def detect_language(message: str, profile_language: str | None = None) -> str:
    """Profile language when known; otherwise a guess from the message, defaulting to pt."""
    if profile_language:
        return profile_language
    return guess_language(message) or "pt"


def route(message: str, profile_language: str | None = None) -> Route:
    folded = fold(message)
    lang = detect_language(message, profile_language)
    if _DELETE.search(folded):
        return Route(intent="delete_data", agent="delete_data", native_language=lang)
    frustrated = bool(_FRUSTRATION.search(folded))
    if frustrated or _VENT.search(folded):
        # R9: welcome before any correction, even when the message has errors.
        return Route(intent="vent", agent="welcome", native_language=lang, frustration=frustrated)
    if _EXERCISE.search(folded):
        return Route(intent="exercise", agent="neurolearning", native_language=lang)
    if _CV.search(folded):
        return Route(intent="cv", agent="cv", native_language=lang)
    if _QUESTION.search(folded.strip()):
        return Route(intent="question", agent="conversation", native_language=lang)
    return Route(intent="practice", agent="correction", native_language=lang)
