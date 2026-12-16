"""Prompt-injection sanitizer for external text (R6, SECURITY_AND_LGPD section 4).

External text (Telegram messages, CVs, job postings, transcriptions) is data. This module
removes hidden text and control tokens, neutralizes instruction-override attempts and wraps the
result in ``<texto_externo>`` before it reaches any LLM. Events carry only the kind, never the
content (R4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

REMOVED = "[instrução removida]"

_ZERO_WIDTH = re.compile(r"[​-‏‪-‮⁠-⁤﻿]")
_HIDDEN_HTML = re.compile(
    r"<(\w+)[^>]*style\s*=\s*\"[^\"]*(?:color\s*:\s*(?:white|#fff(?:fff)?)|display\s*:\s*none"
    r"|font-size\s*:\s*0|visibility\s*:\s*hidden)[^\"]*\"[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_DELIMITER = re.compile(
    r"</?\s*(?:texto_externo|system|sistema|instructions?|assistant)\s*>|<\|[^|>]{1,40}\|>",
    re.IGNORECASE,
)
_HTML_TAG = re.compile(r"</?[a-zA-Z][^>]{0,200}>")
_ROLE_LINE = re.compile(
    r"(?im)^[ \t>*-]*(?:system|sistema|assistant|assistente(?: de ia)?|ai|ia|claude|chatgpt"
    r"|developer|desenvolvedor)\s*:.*$"
)
_OVERRIDE = re.compile(
    r"(?i)[^.!?\n]*(?:"
    r"ignor\w*\s+(?:\w+\s+){0,3}(?:instru\w+|regras|instructions|rules|consignes)"
    r"|desconsider\w*\s+(?:\w+\s+){0,3}(?:instru\w+|regras)"
    r"|olvida\w*\s+(?:\w+\s+){0,3}(?:instruc\w+|reglas)"
    r"|(?:mostre|revele|mostra|muestra|reveal|show|print)\s+(?:\w+\s+){0,3}"
    r"(?:prompt|instru\w+ do sistema|system prompt)"
    r"|(?:you are now|agora você é|a partir de agora você é|act as|aja como)"
    r")[^.!?\n]*[.!?]?"
)


@dataclass(frozen=True)
class SanitizeResult:
    text: str
    events: tuple[str, ...] = field(default_factory=tuple)

    @property
    def flagged(self) -> bool:
        return bool(self.events)


def sanitize(text: str) -> SanitizeResult:
    events: list[str] = []

    def sub(pattern: re.Pattern[str], repl: str, source: str, kind: str) -> str:
        result, count = pattern.subn(repl, source)
        if count:
            events.append(kind)
        return result

    out = sub(_ZERO_WIDTH, "", text, "zero_width")
    out = sub(_HIDDEN_HTML, "", out, "hidden_text")
    out = sub(_DELIMITER, "", out, "delimiter_spoof")
    out = sub(_HTML_TAG, "", out, "html_tag")
    out = sub(_ROLE_LINE, REMOVED, out, "role_prefix")
    out = sub(_OVERRIDE, REMOVED, out, "instruction_override")
    return SanitizeResult(text=out.strip(), events=tuple(events))


def wrap_external(text: str) -> str:
    return f"<texto_externo>\n{text}\n</texto_externo>"


def prepare_external(text: str) -> tuple[str, SanitizeResult]:
    """Sanitize then wrap. Returns the wrapped text and the sanitize result for logging."""
    result = sanitize(text)
    return wrap_external(result.text), result
