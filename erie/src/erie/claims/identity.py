"""Deterministic claim identity.

Preserved from SHERLOCK: ``claimId = "claim_" + SHA256(lowercase(trim(text)))[:16]``.
Deterministic, content-addressed, idempotent (claimEngine.js:41-43,64-68).
"""

from __future__ import annotations

import hashlib


def claim_id(statement: str | None) -> str:
    """Return the deterministic, content-addressed claim id for a statement.

    Mirrors ``claimEngine.js:41-43``::

        `claim_${crypto.createHash("sha256")
                     .update(String(text || "").toLowerCase().trim())
                     .digest("hex").slice(0, 16)}`

    The empty/None statement yields a stable id (never raises), matching the
    backend's `String(text || "")` coercion.
    """
    if not statement:
        statement = ""
    payload = str(statement).lower().strip().encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    return f"claim_{digest[:16]}"


def is_stable(statement: str | None) -> bool:
    """True if the statement is deterministic (non-empty after trim)."""
    return bool(statement and str(statement).strip())
