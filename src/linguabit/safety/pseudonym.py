"""Pseudonymous learner identifiers for logs and records (SECURITY_AND_LGPD section 5)."""

from __future__ import annotations

import hashlib
import hmac


def pseudonym(identifier: str, key: bytes) -> str:
    if len(key) < 16:
        raise ValueError("pseudonym key must have at least 16 bytes")
    digest = hmac.new(key, identifier.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"p_{digest[:16]}"
