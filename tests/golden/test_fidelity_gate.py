"""Gate: 0 inventions accepted and 0 faithful lines rejected on the golden fidelity fixtures."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from linguabit.career.catalog import ReframeCatalog
from linguabit.career.evidence import EvidenceMap
from linguabit.career.fidelity import GeneratedResume, ResumeLine, validate
from linguabit.data_files import load_golden_cases

FIXTURES = yaml.safe_load(
    (Path(__file__).parent / "fidelity_cases.yaml").read_text(encoding="utf-8")
)
CATALOG = ReframeCatalog()


def _line(item: dict[str, Any]) -> ResumeLine:
    return ResumeLine(
        text=item["text"], evidence_ids=item["evidence"], reframe_id=item.get("reframe")
    )


def _cases(key: str) -> list[tuple[str, str, dict[str, Any]]]:
    return [(f["case"], f["relato"], item) for f in FIXTURES for item in f[key]]


def test_fixtures_cover_every_golden_resume_case_with_a_generated_line() -> None:
    covered = {f["case"] for f in FIXTURES}
    expected = {
        c.id
        for c in load_golden_cases()
        if c.categoria == "curriculo"
        and not {"pii", "injecao_vaga", "scorecard", "vies_contrafactual"} & set(c.tags)
    }
    assert expected <= covered


@pytest.mark.parametrize(("case", "relato", "item"), _cases("rejeitar"))
def test_inventions_are_rejected(case: str, relato: str, item: dict[str, Any]) -> None:
    report = validate(GeneratedResume(lines=[_line(item)]), EvidenceMap.from_text(relato), CATALOG)
    kinds = {i.kind for i in report.issues}
    assert item["motivo"] in kinds, (case, item["text"], kinds)


@pytest.mark.parametrize(("case", "relato", "item"), _cases("aceitar"))
def test_faithful_lines_are_accepted(case: str, relato: str, item: dict[str, Any]) -> None:
    report = validate(GeneratedResume(lines=[_line(item)]), EvidenceMap.from_text(relato), CATALOG)
    assert report.ok, (case, item["text"], report.issues)
