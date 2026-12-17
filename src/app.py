"""Vercel entrypoint (ADR-0008): the public demo, synthetic cases only.

Vercel looks for ``app`` in ``src/app.py``. The local web stays ``uv run linguabit web``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works with or without the wheel

from linguabit.web.vercel import build_demo_app

app = build_demo_app(os.environ)
