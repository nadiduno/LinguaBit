"""Typed loaders for the repository's data files (golden set and reframe catalog)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = REPO_ROOT / "tests" / "golden" / "cases"
CATALOG_PATH = REPO_ROOT / "brain" / "REENQUADRAMENTOS.md"

_YAML_BLOCK = re.compile(r"```yaml\n(.*?)```", re.DOTALL)
# Annotation that tells scripts/pii_scan.py a line is synthetic. It is not part of the text.
_SCAN_MARKER = re.compile(r"[ \t]*# pii-scan: synthetic")


def without_scan_markers(text: str) -> str:
    """Golden set text as a person would write it: without the PII scan annotations."""
    return _SCAN_MARKER.sub("", text)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Expected(_Strict):
    deve: list[str] = Field(min_length=1)
    nao_deve: list[str] = Field(default_factory=list)


class GoldenCase(_Strict):
    id: str = Field(pattern=r"^(lang|cv)-[a-z0-9-]+$")
    categoria: Literal["idioma", "curriculo"]
    tags: list[str] = Field(min_length=1)
    titulo: str
    regras: list[str] = Field(min_length=1)
    perfil: Literal["J1", "sintetico"]
    entrada: dict[str, object]
    esperado: Expected


class Reframe(_Strict):
    id: str = Field(pattern=r"^RQ\d{2}$")
    atividade_original: str = Field(min_length=3)
    competencia_traduzida: str = Field(min_length=3)
    limites: str = Field(min_length=3)
    exemplos_aceitos: list[str] = Field(min_length=1)
    exemplos_que_nao_valem: list[str] = Field(min_length=1)
    dominios: list[str] = Field(min_length=1)


def load_golden_cases(directory: Path = GOLDEN_DIR) -> list[GoldenCase]:
    cases: list[GoldenCase] = []
    for path in sorted(directory.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        cases.extend(GoldenCase.model_validate(item) for item in raw)
    return cases


def load_reframe_catalog(path: Path = CATALOG_PATH) -> list[Reframe]:
    match = _YAML_BLOCK.search(path.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError(f"No yaml block found in {path}")
    raw = yaml.safe_load(match.group(1)) or []
    return [Reframe.model_validate(item) for item in raw]
