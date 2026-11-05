"""
Asynchronous seed primitives for ARCHEngine.

The response is not the persistent artifact.
The seed is.

Seeds are lightweight cognitive objects that can persist beyond the current
interaction while evidence accumulates over time.

These objects are structural only. They do not monitor, promote, resolve, or
execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


SEED_VERSION = "0.1.0"

SEED_EVENT_TYPES = (
    "SEED_CREATE",
    "SEED_UPDATE",
    "SEED_PROMOTE",
    "SEED_RESOLVE",
    "SEED_DISCARD",
)

SEED_STATUSES = (
    "candidate",
    "dormant",
    "active",
    "resolved",
    "discarded",
    "promoted",
    "archived",
)


@dataclass(slots=True)
class SeedEvidence:
    """Evidence attached to an asynchronous seed."""

    evidence_id: str = field(default_factory=lambda: str(uuid4()))
    seed_id: str | None = None
    source: str = "unknown"
    weight_delta: float = 0.0
    confidence_delta: float = 0.0
    summary: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed evidence record."""
        return asdict(self)


@dataclass(slots=True)
class AsyncSeed:
    """Persistent cognitive seed.

    A seed may remain unresolved while evidence accumulates over time.
    """

    seed_id: str = field(default_factory=lambda: str(uuid4()))
    seed_type: str = "general"
    label: str | None = None
    weight: float = 0.0
    confidence: float = 0.0
    status: str = "dormant"
    evidence: list[SeedEvidence] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_ts: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable asynchronous seed."""
        return asdict(self)


@dataclass(slots=True)
class SeedEvent:
    """Seed lifecycle event.

    Events describe seed changes. They do not execute lifecycle transitions.
    """

    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: str = "SEED_UPDATE"
    seed_id: str | None = None
    packet_id: str | None = None
    evidence: SeedEvidence | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed event."""
        return asdict(self)


@dataclass(slots=True)
class SeedTrace:
    """Operator-visible seed trace."""

    packet_id: str | None = None
    seeds: list[AsyncSeed] = field(default_factory=list)
    events: list[SeedEvent] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed trace."""
        return asdict(self)
