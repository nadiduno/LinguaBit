"""PII scrubber and round-trip (specs/SECURITY_AND_LGPD.md section 3, R4, R5).

``scrub`` replaces personal data with stable placeholders such as ``[[NOME_1]]`` and returns a
map kept only on the local disk. ``restore`` puts the data back. ``restore(*scrub(x)) == x``
for every input, including text that already contains placeholder-like tokens.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

PLACEHOLDER_RE = re.compile(r"\[\[([A-Z]+)_(\d+)\]\]")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_RNM = re.compile(r"\b[A-Z]\d{6}-?[0-9A-Z]\b")
_PHONE = re.compile(r"(?:\+\d{1,3}\s?)?\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b")
_CEP = re.compile(r"\b\d{5}-\d{3}\b")
_ADDRESS = re.compile(
    r"\b(?:Rua|R\.|Avenida|Av\.?|Travessa|Tv\.|Alameda|Estrada|Rodovia|Beco|Ramal)"
    r"\s+[^,\n]{2,60}(?:,\s*(?:n[ºo°.]?\s*)?\d{1,5})?",
)
_BIRTH = re.compile(
    r"(?i)(?<=nascid[oa] em )\d{1,2}/\d{1,2}/\d{2,4}"
    r"|(?<=data de nascimento: )\d{1,2}/\d{1,2}/\d{2,4}"
    r"|(?<=nascimento: )\d{1,2}/\d{1,2}/\d{2,4}"
)
_NAME_INTRO = re.compile(
    r"(?:(?<=[Mm]eu nome é )|(?<=[Mm]e chamo )|(?<=[Mm]i nombre es )|(?<=[Mm]e llamo )"
    # English, French and Haitian Creole: learners of English introduce themselves in English.
    r"|(?<=[Mm]y name is )|(?<=[Mm]y name's )|(?<=[Jj]e m'appelle )|(?<=[Mm]on nom est )"
    r"|(?<=[Mm]wen rele ))"
    r"[A-ZÀ-Ý][a-zà-ÿ]+(?: (?:de |da |dos |del )?[A-ZÀ-Ý][a-zà-ÿ]+){0,3}"
)

# R5: never inferred; masked before analysis when the person mentions them.
SENSITIVE_TERMS: tuple[str, ...] = (
    "quilombola",
    "indígena",
    "indigena",
    "religião",
    "religion",
    "religión",
    "evangélic",
    "católic",
    "muçulman",
    "islã",
    "candomblé",
    "umbanda",
    "igreja",
    "mesquita",
    "deficiência",
    "deficiente",
    "hiv",
    "gravidez",
    "grávida",
    "gay",
    "lésbica",
    "bissexual",
    "transexual",
    "pessoa trans",
)
_SENSITIVE = re.compile(
    r"(?i)\b(?:" + "|".join(re.escape(t) for t in SENSITIVE_TERMS) + r")\w*",
)


class InventedPlaceholderError(ValueError):
    """The LLM output contains a placeholder that was never issued."""


@dataclass
class PiiMap:
    """placeholder -> original text. Kept only on the local disk, never sent to an LLM."""

    entries: dict[str, str] = field(default_factory=dict)
    _reverse: dict[tuple[str, str], str] = field(default_factory=dict, repr=False)
    _counters: dict[str, int] = field(default_factory=dict, repr=False)

    def placeholder_for(self, kind: str, original: str) -> str:
        key = (kind, original)
        if key not in self._reverse:
            n = self._counters.get(kind, 0) + 1
            self._counters[kind] = n
            ph = f"[[{kind}_{n}]]"
            self._reverse[key] = ph
            self.entries[ph] = original
        return self._reverse[key]

    def kinds(self) -> set[str]:
        return {PLACEHOLDER_RE.fullmatch(p).group(1) for p in self.entries}  # type: ignore[union-attr]


def _replace(text: str, pattern: re.Pattern[str], kind: str, pii_map: PiiMap) -> str:
    return pattern.sub(lambda m: pii_map.placeholder_for(kind, m.group(0)), text)


def _replace_literals(text: str, values: Iterable[str], kind: str, pii_map: PiiMap) -> str:
    for value in sorted({v for v in values if v.strip()}, key=len, reverse=True):
        pattern = re.compile(r"(?<!\w)" + re.escape(value) + r"(?!\w)")
        text = _replace(text, pattern, kind, pii_map)
    return text


def scrub(
    text: str,
    known_names: Sequence[str] = (),
    pii_map: PiiMap | None = None,
    mask_sensitive: bool = True,
) -> tuple[str, PiiMap]:
    pii_map = pii_map or PiiMap()
    # 1. Existing placeholder-like tokens are escaped so restore stays exact.
    out = _replace(text, PLACEHOLDER_RE, "LIT", pii_map)
    # 2. Structured identifiers, most specific first.
    for pattern, kind in (
        (_EMAIL, "EMAIL"),
        (_URL, "LINK"),
        (_BIRTH, "NASC"),
        (_CPF, "DOC"),
        (_RNM, "DOC"),
        (_CEP, "END"),
        (_PHONE, "TEL"),
        (_ADDRESS, "END"),
    ):
        out = _replace(out, pattern, kind, pii_map)
    # 3. Names: known names (e.g., CV header) and self-introductions.
    introduced = [m.group(0) for m in _NAME_INTRO.finditer(out)]
    out = _replace_literals(out, [*known_names, *introduced], "NOME", pii_map)
    # 4. Sensitive attributes (R5).
    if mask_sensitive:
        out = _replace(out, _SENSITIVE, "SENSIVEL", pii_map)
    return out, pii_map


def check_placeholders(text: str, pii_map: PiiMap) -> None:
    for match in PLACEHOLDER_RE.finditer(text):
        if match.group(0) not in pii_map.entries:
            raise InventedPlaceholderError(match.group(0))


def restore(text: str, pii_map: PiiMap) -> str:
    """Undo ``scrub``. Placeholders are expanded newest first: a later match (an address,
    say) may contain an earlier placeholder, which is then expanded in turn. Escaped literals
    (``LIT``) are issued first, so they are expanded last and never re-processed."""
    check_placeholders(text, pii_map)
    for placeholder, original in reversed(list(pii_map.entries.items())):
        text = text.replace(placeholder, original)
    return text
