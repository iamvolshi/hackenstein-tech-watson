"""Deterministic session identity.

ERIE-authoritative identity strategy — the session_id is derived from the
investigation id + schema version, not from execution state.

  session_id = "session_" + sha256(investigation_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.session.exceptions import SessionIdentityError
from erie.session.models import SessionIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "SESSION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_session_id",
    "session_identity",
    "is_session_id",
    "normalize_investigation_id",
    "SessionIdentity",
    "Investigation",
    "CanonicalInvestigation",
]

IDENTITY_HASH_LENGTH = 16
SESSION_PREFIX = "session_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_session_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a session id (``session_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SESSION_PREFIX)


def normalize_investigation_id(iid: str | None) -> str:
    """Normalize an investigation id for identity derivation."""
    if not iid:
        return ""
    return str(iid).lower().strip()


def canonical_session_id(
    investigation_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic session id from investigation id + schema version."""
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise SessionIdentityError(
            "Investigation id is required for session_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{SESSION_PREFIX}{_truncate(_sha256_hex(payload))}"


def session_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> SessionIdentity:
    """Compute the deterministic identity bundle for a session."""
    normalized = normalize_investigation_id(investigation.investigation_id)
    if not normalized:
        raise SessionIdentityError(
            "Investigation id is required for session identity."
        )
    return SessionIdentity(
        session_id=canonical_session_id(
            investigation.investigation_id, schema_version=schema_version
        ),
        investigation_id=normalized,
        investigation_canonical_id=investigation.canonical_id,
    )
