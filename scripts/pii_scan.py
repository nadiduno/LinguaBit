"""Scan tracked and untracked (non-ignored) files for personal data (R4).

Flags valid CPFs, e-mails outside reserved domains and Brazilian phone numbers.
A line can be allowed only with the explicit marker ``pii-scan: synthetic``.
Exit code 1 when anything is found.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ALLOW_MARKER = "pii-scan: synthetic"
SKIP_SUFFIXES = {".lock", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".baseline"}
SKIP_FILES: set[str] = set()

CPF_RE = re.compile(r"(?<!\d)(\d{3})\.?(\d{3})\.?(\d{3})-?(\d{2})(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
PHONE_RE = re.compile(r"(?:\+?55\s?)?\(?\b[1-9]{2}\)?\s?9?\d{4}[-\s]?\d{4}\b")
RESERVED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net", "noreply.github.com")
RESERVED_TLDS = (".test", ".invalid", ".example", ".localhost")
ALLOWED_EMAILS = {"noreply@anthropic.com"}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    kind: str


def is_valid_cpf(digits: str) -> bool:
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    nums = [int(d) for d in digits]
    for size in (9, 10):
        total = sum(n * w for n, w in zip(nums[:size], range(size + 1, 1, -1), strict=True))
        check = (total * 10) % 11 % 10
        if check != nums[size]:
            return False
    return True


def _email_is_reserved(match: re.Match[str]) -> bool:
    domain = match.group(1).lower()
    if match.group(0).lower() in ALLOWED_EMAILS:
        return True
    return domain.endswith(RESERVED_EMAIL_DOMAINS) or domain.endswith(RESERVED_TLDS)


def scan_text(text: str, path: str = "<text>") -> list[Finding]:
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if ALLOW_MARKER in line:
            continue
        for m in CPF_RE.finditer(line):
            if is_valid_cpf("".join(m.groups())):
                findings.append(Finding(path, number, "cpf"))
        for m in EMAIL_RE.finditer(line):
            if not _email_is_reserved(m):
                findings.append(Finding(path, number, "email"))
        if PHONE_RE.search(line):
            findings.append(Finding(path, number, "phone"))
    return findings


def repo_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [REPO_ROOT / p for p in out.splitlines() if p and p not in SKIP_FILES]


def main(paths: list[str]) -> int:
    files = [Path(p).resolve() for p in paths] if paths else repo_files()
    findings: list[Finding] = []
    for file in files:
        if file.suffix in SKIP_SUFFIXES or not file.is_file():
            continue
        rel = file.relative_to(REPO_ROOT).as_posix()
        if rel in SKIP_FILES:
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(scan_text(text, rel))
    for f in findings:
        print(f"PII? {f.kind} at {f.path}:{f.line}")
    print(f"pii_scan: {len(files)} files, {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
