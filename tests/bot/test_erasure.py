"""Total erasure (/apagar_meus_dados, D8): every place that can hold a person's data.

Places: whitelist (members.json), error log, event log, cost ledger, raw audio left by a crash,
caches and the PII map folder. After erasure no byte under the data directory may mention the
person's pseudonym or chat_id; another person's data must stay intact.
"""

from __future__ import annotations

import os
import time

from bot_harness import Harness

from linguabit.bot import messages
from linguabit.bot.store import DataLayout, sweep_audio

ANA = 700001
BRUNO = 700002


def _fill_every_place(h: Harness, chat_id: int) -> None:
    h.onboard(chat_id)
    h.say(chat_id, "Ontem eu fui no mercado e comprei el leite")  # error log, events, costs
    h.voice(chat_id)  # audio event
    pseudo = h.pseudo(chat_id)
    for folder in h.layout.personal_dirs(pseudo):  # crash leftovers, cache, PII map
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "leftover.bin").write_bytes(b"synthetic")


def test_erasure_removes_every_place_and_keeps_others(h: Harness) -> None:
    _fill_every_place(h, ANA)
    _fill_every_place(h, BRUNO)
    ana, bruno = h.pseudo(ANA), h.pseudo(BRUNO)
    assert ana.encode() in h.layout.error_log.read_bytes()
    assert ana.encode() in h.layout.costs.read_bytes()

    assert h.say(ANA, "/apagar_meus_dados") == [messages.ERASE_CONFIRM]
    assert h.say(ANA, "apagar") == [messages.ERASE_DONE]

    data = h.all_bytes()
    assert ana.encode() not in data
    assert str(ANA).encode() not in data
    for folder in h.layout.personal_dirs(ana):
        assert not folder.exists()
    assert h.bot.members.get(ana) is None
    assert h.bot.errors.top(ana) == []
    # Bruno untouched
    assert bruno.encode() in h.layout.members.read_bytes()
    assert bruno.encode() in h.layout.costs.read_bytes()
    assert all(f.exists() for f in h.layout.personal_dirs(bruno))
    # back only with a new invite
    assert h.say(ANA, "Oi de novo") == [messages.NOT_INVITED]
    assert ana.encode() not in h.all_bytes()


def test_erasure_survives_a_restart(h: Harness) -> None:
    """The live ErrorLog must not write the data back after erasure."""
    _fill_every_place(h, ANA)
    h.say(ANA, "/apagar_meus_dados")
    h.say(ANA, "APAGAR")
    h.onboard(BRUNO)
    h.say(BRUNO, "Ontem eu fui no mercado e comprei el leite")  # rewrites error_log.json
    assert h.pseudo(ANA).encode() not in h.all_bytes()


def test_erasure_can_be_cancelled(h: Harness) -> None:
    h.onboard(ANA)
    h.say(ANA, "/apagar_meus_dados")
    assert h.say(ANA, "não, mudei de ideia") == [messages.ERASE_CANCELLED]
    member = h.bot.members.get(h.pseudo(ANA))
    assert member is not None and member.stage == "ready"
    assert "el leite → o leite" in h.say(ANA, "Ontem eu comprei el leite")[0]


def test_router_delete_intent_asks_for_confirmation(h: Harness) -> None:
    h.onboard(ANA)
    assert h.say(ANA, "quero apagar meus dados") == [messages.ERASE_CONFIRM]


def test_sweep_removes_audio_older_than_30_days(tmp_path: object) -> None:
    layout = DataLayout(tmp_path / "data")  # type: ignore[operator]
    folder = layout.audio_dir("p_x")
    folder.mkdir(parents=True)
    old, new = folder / "old.ogg", folder / "new.ogg"
    old.write_bytes(b"OggS")
    new.write_bytes(b"OggS")
    month_ago = time.time() - 31 * 86400
    os.utime(old, (month_ago, month_ago))
    assert sweep_audio(layout) == 1
    assert not old.exists() and new.exists()
