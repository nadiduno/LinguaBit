"""Run every quality gate: lint, format, types, tests, secret scan and PII scan.

Usage: uv run python scripts/verify.py
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from linguabit.data_files import load_golden_cases, load_reframe_catalog  # noqa: E402


def _tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [p for p in out.splitlines() if p and (REPO_ROOT / p).is_file()]


def _steps() -> list[tuple[str, list[str]]]:
    py = sys.executable
    return [
        ("lint (ruff)", [py, "-m", "ruff", "check", "."]),
        ("format (ruff)", [py, "-m", "ruff", "format", "--check", "."]),
        ("types (mypy)", [py, "-m", "mypy"]),
        ("tests (pytest)", [py, "-m", "pytest"]),
        (
            "secret scan (detect-secrets)",
            [
                py,
                "-m",
                "detect_secrets.pre_commit_hook",
                "--baseline",
                ".secrets.baseline",
                *_tracked_files(),
            ],
        ),
        ("PII scan", [py, "scripts/pii_scan.py"]),
    ]


def main() -> int:
    results: list[tuple[str, bool, float]] = []
    for name, cmd in _steps():
        start = time.perf_counter()
        proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
        ok = proc.returncode == 0
        results.append((name, ok, time.perf_counter() - start))
        if not ok:
            print(f"--- {name} failed ---")
            print((proc.stdout + proc.stderr).strip()[-3000:])

    cases = load_golden_cases()
    language = sum(1 for c in cases if c.categoria == "idioma")
    print()
    for name, ok, secs in results:
        print(f"[{'OK' if ok else 'FAIL'}] {name} ({secs:.1f}s)")
    print(f"golden set: {len(cases)} cases ({language} idioma, {len(cases) - language} curriculo)")
    print(f"reframe catalog: {len(load_reframe_catalog())} pairs")
    all_ok = all(ok for _, ok, _ in results)
    print("verify: GREEN" if all_ok else "verify: RED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
