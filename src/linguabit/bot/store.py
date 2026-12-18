"""Local storage for the bot, with every per-person location known so erasure is total (D8).

Minimization (R4, SECURITY_AND_LGPD sections 1, 5, 6):
- the whitelist holds pseudonyms (HMAC of the chat_id), never the chat_id itself;
- invites are stored as hashes and deleted when used, so no record links an invite to a person;
- logs and the cost ledger hold metadata only, keyed by pseudonym;
- no message text is ever written to disk. Raw audio lives in ``tmp/audio/<pseudonym>`` only
  until it is transcribed.

Plain JSON files (not SQLite): a deleted SQLite row can survive in free pages, and the erasure
test scans every byte under the data directory.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import shutil
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from linguabit.pedagogy.error_log import ErrorLog

Stage = Literal["adult", "consent", "language", "target", "ready", "erase_confirm"]
# No 0/O or 1/I, so codes are easy to type.
INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # pragma: allowlist secret
INVITE_TTL = timedelta(days=7)
COST_RETENTION = timedelta(days=365)  # "Custos por pessoa: 12 meses"
AUDIO_RETENTION = timedelta(days=30)  # D8: raw audio at most 30 days, even after a crash


def now() -> datetime:
    return datetime.now(UTC)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


@dataclass(frozen=True)
class DataLayout:
    root: Path

    @property
    def members(self) -> Path:
        return self.root / "members.json"

    @property
    def invites(self) -> Path:
        return self.root / "invites.json"

    @property
    def error_log(self) -> Path:
        return self.root / "error_log.json"

    @property
    def events(self) -> Path:
        return self.root / "logs" / "bot.jsonl"

    @property
    def costs(self) -> Path:
        return self.root / "costs.jsonl"

    @property
    def review_queue(self) -> Path:
        return self.root / "review_queue.jsonl"

    @property
    def state(self) -> Path:
        return self.root / "bot_state.json"

    def audio_dir(self, pseudo: str) -> Path:
        return self.root / "tmp" / "audio" / pseudo

    def cache_dir(self, pseudo: str) -> Path:
        return self.root / "cache" / pseudo

    def pii_dir(self, pseudo: str) -> Path:
        return self.root / "pii" / pseudo

    def personal_dirs(self, pseudo: str) -> list[Path]:
        return [self.audio_dir(pseudo), self.cache_dir(pseudo), self.pii_dir(pseudo)]

    def jsonl_logs(self) -> list[Path]:
        return [self.events, self.costs]


@dataclass
class Member:
    stage: Stage = "adult"
    native_language: str = "pt"
    target_language: str = "pt"  # what the person studies: pt or en (English for IT)
    voice_replies: bool = True  # answer audio with audio (/voz turns it off and on)
    adult_confirmed: bool = False
    consent_study_at: str | None = None
    previous_stage: Stage | None = None


@dataclass
class MemberStore:
    layout: DataLayout
    _members: dict[str, Member] = field(default_factory=dict)

    def __post_init__(self) -> None:
        raw = _read_json(self.layout.members)
        self._members = {k: Member(**v) for k, v in raw.items()}

    def get(self, pseudo: str) -> Member | None:
        return self._members.get(pseudo)

    def put(self, pseudo: str, member: Member) -> None:
        self._members[pseudo] = member
        self._save()

    def remove(self, pseudo: str) -> None:
        if self._members.pop(pseudo, None) is not None:
            self._save()

    def __len__(self) -> int:
        return len(self._members)

    def _save(self) -> None:
        _write_json(self.layout.members, {k: asdict(v) for k, v in self._members.items()})


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


@dataclass
class InviteStore:
    layout: DataLayout

    def create(self) -> str:
        code = "".join(secrets.choice(INVITE_ALPHABET) for _ in range(8))
        invites = _read_json(self.layout.invites)
        invites[_hash_code(code)] = {"expires_at": (now() + INVITE_TTL).isoformat()}
        _write_json(self.layout.invites, invites)
        return code

    def redeem(self, code: str) -> bool:
        """Single use: the entry is deleted, so nothing links the invite to the person."""
        invites = _read_json(self.layout.invites)
        entry = invites.pop(_hash_code(code), None)
        if entry is None:
            return False
        _write_json(self.layout.invites, invites)
        return datetime.fromisoformat(entry["expires_at"]) > now()

    def pending(self) -> int:
        return sum(
            datetime.fromisoformat(v["expires_at"]) > now()
            for v in _read_json(self.layout.invites).values()
        )


# "confidence": the transcription confidence (a rounded number, never the text).
_EVENT_FIELDS = {
    "agent",
    "intent",
    "lang",
    "length",
    "latency_ms",
    "reason",
    "kind",
    "count",
    "confidence",
}


@dataclass
class EventLog:
    """Metadata-only JSONL log (SECURITY_AND_LGPD section 5). Never message content."""

    layout: DataLayout

    def write(self, pseudo: str, event: str, **meta: str | int | float) -> None:
        unknown = set(meta) - _EVENT_FIELDS
        if unknown:
            raise ValueError(f"field not allowed in logs: {sorted(unknown)}")
        entry = {"at": now().isoformat(), "pseudo": pseudo, "event": event, **meta}
        _append_jsonl(self.layout.events, entry)


def _append_jsonl(path: Path, entry: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _rewrite_jsonl(path: Path, keep: Any) -> int:
    """Keeps the lines for which ``keep(entry)`` is true; returns how many were dropped."""
    if not path.is_file():
        return 0
    kept: list[str] = []
    dropped = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if keep(json.loads(line)):
            kept.append(line)
        else:
            dropped += 1
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(f"{ln}\n" for ln in kept), encoding="utf-8")
    tmp.replace(path)
    return dropped


@dataclass
class CostLedger:
    """Records each cost estimate per pseudonym (R7) and also shows it to the admin."""

    layout: DataLayout
    printer: Any = print
    current: str = "admin"

    def notify(self, estimate: Any) -> None:
        self.printer(estimate.summary())
        _append_jsonl(
            self.layout.costs,
            {
                "at": now().isoformat(),
                "pseudo": self.current,
                "task": estimate.task,
                "provider": estimate.provider,
                "model": estimate.model,
                "usd_max": estimate.usd_max,
            },
        )

    def prune(self) -> int:
        limit = now() - COST_RETENTION
        return _rewrite_jsonl(self.layout.costs, lambda e: datetime.fromisoformat(e["at"]) > limit)

    def summary(self, days: int = 30) -> dict[str, Any]:
        limit = now() - timedelta(days=days)
        total = 0.0
        calls = 0
        people: set[str] = set()
        by_provider: dict[str, float] = {}
        if self.layout.costs.is_file():
            for line in self.layout.costs.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                e = json.loads(line)
                if datetime.fromisoformat(e["at"]) < limit:
                    continue
                calls += 1
                total += float(e["usd_max"])
                people.add(e["pseudo"])
                by_provider[e["provider"]] = by_provider.get(e["provider"], 0.0) + e["usd_max"]
        return {
            "days": days,
            "calls": calls,
            "people": len(people),
            "usd_max": total,
            "by_provider": by_provider,
        }


def erase_person(
    layout: DataLayout,
    pseudo: str,
    members: MemberStore | None = None,
    errors: ErrorLog | None = None,
) -> list[str]:
    """Total erasure (D8, SECURITY_AND_LGPD section 6). Returns the places that were cleaned.

    Pass the live ``members`` and ``errors`` objects when the bot is running, so an in-memory
    copy cannot write the data back later.
    """
    cleaned: list[str] = []
    store = members or MemberStore(layout)
    if store.get(pseudo) is not None:
        store.remove(pseudo)
        cleaned.append("whitelist")
    log = errors or ErrorLog(layout.error_log)
    if log.top(pseudo):
        log.forget(pseudo)
        cleaned.append("error_log")
    for path in layout.jsonl_logs():
        if _rewrite_jsonl(path, lambda e: e.get("pseudo") != pseudo):
            cleaned.append(path.name)
    for directory in layout.personal_dirs(pseudo):
        if directory.exists():
            shutil.rmtree(directory)
            cleaned.append(directory.parent.name)
    return cleaned


def sweep_audio(layout: DataLayout) -> int:
    """Deletes raw audio older than 30 days, left behind by a crash (D8)."""
    base = layout.root / "tmp" / "audio"
    if not base.exists():
        return 0
    limit = (now() - AUDIO_RETENTION).timestamp()
    removed = 0
    for path in base.rglob("*"):
        if path.is_file() and path.stat().st_mtime < limit:
            path.unlink()
            removed += 1
    return removed
