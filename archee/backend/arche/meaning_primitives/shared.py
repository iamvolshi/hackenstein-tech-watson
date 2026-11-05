"""Shared helpers for ARCHE meaning primitives."""

from __future__ import annotations

from datetime import UTC, datetime


MEANING_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for meaning-continent records."""
    return datetime.now(UTC).isoformat()
