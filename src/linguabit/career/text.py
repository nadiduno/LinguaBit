"""Small text helpers shared by the career modules."""

from __future__ import annotations

import re
import unicodedata

_WORD = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a o as os de da do das dos e em no na nos nas um uma com por para que se ao aos "
    "the and of in on for to with el la los las y en con del".split()
)


def fold(text: str) -> str:
    """Lowercase and strip accents: 'Técnica' -> 'tecnica'."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def keywords(text: str, min_len: int = 4, stem: int = 5) -> set[str]:
    """Crude stems of content words, enough for lexical evidence matching."""
    return {
        w[:stem] for w in _WORD.findall(fold(text)) if len(w) >= min_len and w not in _STOPWORDS
    }


def digits_groups(text: str) -> set[str]:
    """Numbers in a text with separators removed: '1.500,00' -> {'150000'}; '2019' -> {'2019'}."""
    return {re.sub(r"[.,\s]", "", m) for m in re.findall(r"\d[\d.,]*\d|\d", text)}
