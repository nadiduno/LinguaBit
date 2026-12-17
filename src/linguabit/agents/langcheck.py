"""Lightweight language guess for short explanations (no external dependency).

Built after the 2026-12-16 live run, where a local model declared Spanish explanations but wrote
them in Portuguese. Returns ``None`` when unsure: the check only blocks clear mismatches.
"""

from __future__ import annotations

import re

_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)

# Function words that are frequent in one language and rare in the others.
_MARKERS: dict[str, frozenset[str]] = {
    "pt": frozenset(
        "não você é são isso também um uma do da dos das em com ao pra palavra usamos "
        "português ele ela eles elas e quando forma correta sempre está aqui".split()
    ),
    "es": frozenset(
        "el los las del es un una en con y usted tú muy pero también palabra decimos "
        "portugués español forma correcta siempre aquí está se dice".split()
    ),
    "fr": frozenset(
        "le les des est une et dans pour vous je pas ce du au avec sur français mot "
        "toujours ici on dit".split()
    ),
    "en": frozenset(
        "the is and of to you in for we with this that are use it word always here say".split()
    ),
    "ht": frozenset(
        "mwen nou yo nan ak sa yon gen fè kijan paske tankou lè pa ou li mo toujou isit "
        "nou di kreyòl".split()
    ),
}
# Markers shared between languages count for neither.
_SHARED = {w for a in _MARKERS for b in _MARKERS if a < b for w in _MARKERS[a] & _MARKERS[b]}
_ARABIC = re.compile(r"[؀-ۿ]")
# Quoted spans cite the studied language ('ao' en vez de 'no'); apostrophes inside words
# (l'école) are not quotes, hence the word-boundary lookarounds.
_QUOTED = re.compile(
    '"[^"\\n]*"|\u201c[^\u201d\\n]*\u201d|\u2018[^\u2019\\n]*\u2019|\u00ab[^\u00bb\\n]*\u00bb'
    r"|(?<!\w)'[^'\n]*'(?!\w)"
)


def strip_quoted(text: str) -> str:
    """Drop quoted citations so they do not count as the explanation's language."""
    return _QUOTED.sub(" ", text)


def guess_language(text: str) -> str | None:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return None
    if len(_ARABIC.findall(text)) / len(letters) >= 0.3:
        return "ar"
    words = [w.lower() for w in _WORD.findall(text)]
    scores = {
        lang: sum(1 for w in words if w in markers and w not in _SHARED)
        for lang, markers in _MARKERS.items()
    }
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, top), (_, second) = ranked[0], ranked[1]
    if top >= 2 and top >= 2 * second:
        return best
    return None
