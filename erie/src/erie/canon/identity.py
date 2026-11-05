"""Deterministic canon-event identity.

ERIE-authoritative identity strategy — every id is a pure function of the
event's canonical semantics (kind + description + normalized temporal ref).
No UUIDs, no timestamps of creation, no runtime state, no Firestore ids
participate in any identity.

  timestamp_key = epoch_millis (exact) | date_only string | "range:start|end" | "unknown"
  event_id      = "event_"     + sha256(event_type|description|timestamp_key)[:16]
  canonical_id  = "canon_"     + sha256(event_type|description|timestamp_key)[:16]

The temporal reference used for identity is the *normalized temporal
representation*, not a creation timestamp or storage id. Identity is stable
across re-ingestion, re-processing, and cross-investigation reuse.

References:
  - decisionLedgerModel.js:41-43,71-86: deterministic claimId from SHA256[:16].
  - investigationTimelineModel.js:10-21: timestamp normalization + ordering.
  - entity identity.py: entity_id = "entity_" + sha256(type + ":" + normalized_name)[:16]
"""

from __future__ import annotations

from erie.canon.models import (
    TemporalReference,
    _format_type_value,
    is_valid_canon_event_type,
    register_canon_event_type,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "CANONICAL_EVENT_PREFIX",
    "CANON_EVENT_PREFIX",
    "SEPARATOR",
    "EVENT_ID_PREFIX",
    "canonical_event_id",
    "event_id",
    "event_identity",
    "normalize_description",
    "normalize_temporal_ref",
    "is_canon_event_id",
    "is_canonical_event_id",
    "register_canon_event_type",
    "is_valid_canon_event_type",
]

IDENTITY_HASH_LENGTH = 16
CANON_EVENT_PREFIX = "canon_"
CANONICAL_EVENT_PREFIX = "canon_"
EVENT_ID_PREFIX = "event_"
SEPARATOR = "|"


def is_canon_event_id(eid: str | None) -> bool:
    """True if ``eid`` looks like a canon event id (``event_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(EVENT_ID_PREFIX)


def is_canonical_event_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a canonical canon event id (``canon_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CANON_EVENT_PREFIX)


def normalize_description(desc: str | None) -> str:
    """Normalize an event description for identity derivation.

    Mirrors SHERLOCK's normalization pattern (lowercase, strip, collapse
    whitespace) from ``specialistIdentity.js:124-128`` and
    ``claimEngine.js:41-43``.
    """
    if not desc:
        return ""
    return " ".join(str(desc).lower().strip().split())


def normalize_temporal_ref(ts: TemporalReference | None) -> str:
    """Produce the deterministic temporal key used for identity.

    For EXACT timestamps: the epoch millis as a string.
    For DATE_ONLY: the date string.
    For RANGE: ``range:{start}|{end}``.
    For INFERRED/ESTIMATED: the best-known epoch millis or partial date or
    description.
    For UNKNOWN: the string ``unknown``.

    This is never the raw input value — only the normalized representation.
    """
    if ts is None:
        return "unknown"
    return ts.temporal_fingerprint()


def _identity_payload(
    event_type: str,
    description: str,
    ts_key: str,
) -> str:
    return (
        f"{_format_type_value(event_type)}{SEPARATOR}"
        f"{normalize_description(description)}{SEPARATOR}"
        f"{ts_key}"
    )


def event_id(
    event_type: str,
    description: str,
    ts: TemporalReference | None,
) -> str:
    """Deterministic event id from event type + description + temporal ref.

    Raises :class:`ValueError` if the event type is not a known built-in or
    registered type.
    """
    if not is_valid_canon_event_type(event_type):
        raise ValueError(
            f"Unknown canon event type {event_type!r}. "
            "Register it with register_canon_event_type first."
        )
    ts_key = normalize_temporal_ref(ts)
    payload = _identity_payload(event_type, description, ts_key)
    return f"{EVENT_ID_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_event_id(
    event_type: str,
    description: str,
    ts: TemporalReference | None,
) -> str:
    """Deterministic canonical id from event type + description + temporal ref.

    Canonicalization dedups by identity: identical events canonicalize to one
    id regardless of source, preserving SHERLOCK's content-based identity and
    deduplication semantics (artifactInventoryModel.js exactDuplicateOf).
    """
    if not is_valid_canon_event_type(event_type):
        raise ValueError(
            f"Unknown canon event type {event_type!r}. "
            "Register it with register_canon_event_type first."
        )
    ts_key = normalize_temporal_ref(ts)
    payload = _identity_payload(event_type, description, ts_key)
    return f"{CANON_EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


class CanonIdentity:
    """The deterministic identity bundle for a canon event."""

    def __init__(
        self,
        event_type: str,
        description: str,
        ts: TemporalReference | None,
    ) -> None:
        self._event_type = _format_type_value(event_type)
        self._description = normalize_description(description)
        self._timestamp_key = normalize_temporal_ref(ts)
        self.event_id = event_id(event_type, description, ts)
        self.canonical_id = canonical_event_id(event_type, description, ts)

    @property
    def event_type(self) -> str:
        return self._event_type

    @property
    def description(self) -> str:
        return self._description

    @property
    def timestamp_key(self) -> str:
        return self._timestamp_key


def event_identity(
    event_type: str,
    description: str,
    ts: TemporalReference | None,
) -> CanonIdentity:
    """Compute the full deterministic identity bundle for a canon event.

    Returns a :class:`CanonIdentity` bundling ``event_id``,
    ``canonical_id``, ``event_type``, ``description``, and
    ``timestamp_key`` so they can be compared, validated, and carried through
    resolution without recomputation.
    """
    return CanonIdentity(event_type, description, ts)
