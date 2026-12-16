"""Number and date normalization (FEATURE_AND_API_SPEC section 2). Ambiguity becomes a question."""

from __future__ import annotations

import re
from decimal import Decimal

from pydantic import BaseModel

_ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_CURRENCY = re.compile(r"^(R\$|US\$|\$|Bs\.?|€)\s*")
_APPROX = re.compile(r"(?i)^(?:uns|umas|cerca de|mais ou menos|aproximadamente|quase)\s+")
_CURRENCY_CODES = {"R$": "BRL", "US$": "USD", "$": "USD", "Bs": "VES", "Bs.": "VES", "€": "EUR"}


class NormalizedNumber(BaseModel):
    raw: str
    value: Decimal | None
    ambiguous: bool = False
    approximate: bool = False
    currency: str | None = None
    normalized: bool = False


class NormalizedDate(BaseModel):
    raw: str
    year: int | None = None
    month: int | None = None
    day: int | None = None
    ambiguous: bool = False
    open_ended: bool = False


def parse_number(raw: str) -> NormalizedNumber:
    text = raw.strip()
    converted = text.translate(_ARABIC_INDIC)
    normalized = converted != text
    approximate = bool(_APPROX.match(converted))
    converted = _APPROX.sub("", converted)
    currency = None
    if m := _CURRENCY.match(converted):
        currency = _CURRENCY_CODES[m.group(1)]
        converted = converted[m.end() :]
    s = converted.strip()

    def result(value: Decimal | None, ambiguous: bool = False) -> NormalizedNumber:
        return NormalizedNumber(
            raw=raw,
            value=value,
            ambiguous=ambiguous,
            approximate=approximate,
            currency=currency,
            normalized=normalized,
        )

    if re.fullmatch(r"\d+", s):
        return result(Decimal(s))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", s):  # 1.500,00
        return result(Decimal(s.replace(".", "").replace(",", ".")))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # 1.500 -> thousand separator (pt-BR)
        return result(Decimal(s.replace(".", "")))
    if re.fullmatch(r"\d{1,3},\d{3}", s):  # 1,500 -> 1,5 or 1500?
        if currency == "BRL":
            return result(Decimal(s.replace(",", ".")))
        return result(None, ambiguous=True)
    if re.fullmatch(r"\d+,\d+", s):  # 1,5
        return result(Decimal(s.replace(",", ".")))
    if re.fullmatch(r"\d+\.\d{1,2}", s):  # 1.5 -> English decimal or typo
        return result(None, ambiguous=True)
    return result(None, ambiguous=True)


_OPEN = re.compile(r"(?i)^(atualmente|até hoje|ate hoje|hoje|atual|presente|actualmente)$")


def parse_date(raw: str) -> NormalizedDate:
    s = raw.strip()
    if _OPEN.match(s):
        return NormalizedDate(raw=raw, open_ended=True)
    if m := re.fullmatch(r"(\d{4})", s):
        return NormalizedDate(raw=raw, year=int(m.group(1)))
    if m := re.fullmatch(r"(\d{1,2})/(\d{4})", s):
        return NormalizedDate(raw=raw, month=int(m.group(1)), year=int(m.group(2)))
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s):
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 31 or b > 31 or (a > 12 and b > 12):
            return NormalizedDate(raw=raw, ambiguous=True)
        if b > 12:  # 04/13/2019: only valid as month/day (US) -> ask, do not assume
            return NormalizedDate(raw=raw, ambiguous=True)
        return NormalizedDate(raw=raw, day=a, month=b, year=year)
    return NormalizedDate(raw=raw, ambiguous=True)
