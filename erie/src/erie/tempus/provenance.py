"""Temporal-domain provenance types.

Re-exports the provenance-related dataclasses from
:data:`erie.tempus.models` so callers can access them from a single
provenance module without importing the full models surface.
"""

from __future__ import annotations

from erie.tempus.models import (
    ChainEntry,
    EventTimestamp,
    TimelineProvenance,
    TimestampAuthority,
)

__all__ = [
    "ChainEntry",
    "EventTimestamp",
    "TimelineProvenance",
    "TimestampAuthority",
]
