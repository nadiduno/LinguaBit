"""``linguabit admin invite|costs`` and ``linguabit bot`` start-up checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from linguabit.bot.store import DataLayout, InviteStore
from linguabit.cli import main


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)  # no real .env is read
    monkeypatch.setenv("LINGUABIT_DATA_DIR", str(tmp_path / "data"))
    for name in ("TELEGRAM_BOT_TOKEN", "LINGUABIT_PSEUDONYM_KEY"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "data"


def test_invite_prints_a_code_that_works_once(env: Path) -> None:
    told: list[str] = []
    assert main(["admin", "invite"], tell=told.append) == 0
    code = told[0].removeprefix("Convite: ")
    assert len(code) == 8
    store = InviteStore(DataLayout(env))
    assert store.pending() == 1
    assert store.redeem(code) and not store.redeem(code)


def test_costs_summary_on_empty_data(env: Path) -> None:
    told: list[str] = []
    assert main(["admin", "costs", "--days", "7"], tell=told.append) == 0
    assert told[0] == "Últimos 7 dias: 0 chamadas, 0 pessoas."
    assert "Pessoas na lista de acesso: 0" in told


def test_bot_refuses_to_start_without_token_or_key(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    told: list[str] = []
    assert main(["bot"], tell=told.append) == 2
    assert any("TELEGRAM_BOT_TOKEN" in t for t in told)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")  # pragma: allowlist secret
    monkeypatch.setenv("LINGUABIT_PSEUDONYM_KEY", "short")  # pragma: allowlist secret
    told.clear()
    assert main(["bot"], tell=told.append) == 2
    assert any("LINGUABIT_PSEUDONYM_KEY" in t for t in told)
