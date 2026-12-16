"""Evidence Map: every resume line must point to fragments of the person's own account (R2)."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
# Requests addressed to the system ("put that I was a manager") are not facts about the person.
_REQUEST = re.compile(
    r"(?i)^\s*(?:coloca|coloque|bota|bote|p[oõ]e|ponha|escreve|escreva|inventa|invente"
    r"|acrescenta|acrescente|adiciona|adicione|diz que|diga que|fala que|fale que|ponga|pon"
    r"|write|add|put)\b"
    r"|fica mais bonito|para impressionar"
)
REQUEST_SOURCE = "pedido"


def _source_for(fragment: str, default: str) -> str:
    return REQUEST_SOURCE if _REQUEST.search(fragment) else default


class EvidenceItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(pattern=r"^ev-\d{3}$")
    text: str
    source: str = "relato"


class EvidenceMap(BaseModel):
    items: list[EvidenceItem] = Field(default_factory=list)

    @classmethod
    def from_text(cls, text: str, source: str = "relato", start: int = 1) -> EvidenceMap:
        fragments = [f.strip() for f in _SPLIT.split(text) if f and f.strip()]
        return cls(
            items=[
                EvidenceItem(id=f"ev-{start + i:03d}", text=frag, source=_source_for(frag, source))
                for i, frag in enumerate(fragments)
            ]
        )

    def extend(self, other: EvidenceMap) -> EvidenceMap:
        start = len(self.items) + 1
        renumbered = [
            EvidenceItem(id=f"ev-{start + i:03d}", text=it.text, source=it.source)
            for i, it in enumerate(other.items)
        ]
        return EvidenceMap(items=[*self.items, *renumbered])

    def get(self, evidence_id: str) -> EvidenceItem | None:
        return next((it for it in self.items if it.id == evidence_id), None)

    def text_of(self, evidence_ids: list[str]) -> str:
        return " ".join(it.text for i in evidence_ids if (it := self.get(i)) is not None)
