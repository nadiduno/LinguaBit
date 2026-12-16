"""Light record of recurring error categories per learner (Phase 1).

Stores only category names under a pseudonym: never the learner's text (R4). It feeds the
neurolearning agent and is never shown raw to the learner.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ErrorLog:
    path: Path | None = None
    _counts: dict[str, Counter[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.path is not None and self.path.is_file():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self._counts = {k: Counter(v) for k, v in raw.items()}

    def record(self, learner: str, categories: list[str]) -> None:
        cleaned = [c.strip().lower()[:40] for c in categories if c.strip()]
        if not cleaned:
            return
        self._counts.setdefault(learner, Counter()).update(cleaned)
        self._save()

    def top(self, learner: str, n: int = 3) -> list[tuple[str, int]]:
        return self._counts.get(learner, Counter()).most_common(n)

    def forget(self, learner: str) -> None:
        self._counts.pop(learner, None)
        self._save()

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({k: dict(v) for k, v in self._counts.items()}), encoding="utf-8"
        )
