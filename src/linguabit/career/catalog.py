"""Reframe catalog (brain/REENQUADRAMENTOS.md) as a typed lookup."""

from __future__ import annotations

import re
from functools import cached_property

from linguabit.career.text import fold
from linguabit.data_files import Reframe, load_reframe_catalog

_PAREN = re.compile(r"\s*\([^)]*\)")


class ReframeCatalog:
    def __init__(self, items: list[Reframe] | None = None) -> None:
        self._items = {r.id: r for r in (items if items is not None else load_reframe_catalog())}

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, reframe_id: object) -> bool:
        return reframe_id in self._items

    def get(self, reframe_id: str) -> Reframe:
        return self._items[reframe_id]

    def items(self) -> list[Reframe]:
        return list(self._items.values())

    @cached_property
    def forbidden_phrases(self) -> frozenset[str]:
        """Folded 'exemplos_que_nao_valem', without explanatory notes in parentheses."""
        phrases = set()
        for item in self._items.values():
            for example in item.exemplos_que_nao_valem:
                cleaned = fold(_PAREN.sub("", example)).strip(" .")
                if cleaned:
                    phrases.add(cleaned)
        return frozenset(phrases)
