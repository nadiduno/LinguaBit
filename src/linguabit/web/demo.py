"""Synthetic inputs for the public demo (ADR-0008): golden set resume cases, never free text.

In demo mode the person picks one of these cases and, optionally, one synthetic job. No real
data can reach the server or the LLM, so the Gemini free tier is allowed (ADR-0007).
"""

from __future__ import annotations

from functools import cache
from typing import Literal

from pydantic import BaseModel

from linguabit.data_files import load_golden_cases, without_scan_markers


class DemoCase(BaseModel):
    id: str
    title: str
    text: str
    source: Literal["relato", "curriculo"]


class DemoJob(BaseModel):
    id: str
    title: str
    text: str


JOB_TITLES = {
    "cv-scorecard": "Atendente de loja",
    "cv-job-injection": "Atendente de loja, com uma instrução escondida no texto",
}


@cache
def demo_cases() -> dict[str, DemoCase]:
    cases: dict[str, DemoCase] = {}
    for case in load_golden_cases():
        if case.categoria != "curriculo":
            continue
        for key in ("relato", "curriculo"):
            text = case.entrada.get(key)
            if isinstance(text, str) and text.strip():
                cases[case.id] = DemoCase(
                    id=case.id,
                    title=case.titulo,
                    text=without_scan_markers(text),
                    source="relato" if key == "relato" else "curriculo",
                )
                break
    return cases


@cache
def demo_jobs() -> dict[str, DemoJob]:
    jobs: dict[str, DemoJob] = {}
    for case in load_golden_cases():
        text = case.entrada.get("vaga")
        if case.id in JOB_TITLES and isinstance(text, str):
            jobs[case.id] = DemoJob(
                id=case.id, title=JOB_TITLES[case.id], text=without_scan_markers(text)
            )
    return jobs
