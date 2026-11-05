"""
Archive and trainer primitives for ARCHEngine.

Trainers ask: were we right?
Archive stores evidence, snapshots, seed updates, failed paths, and learning
material without becoming raw transcript storage by default.

These objects are structural only. They do not write storage, evaluate outcomes,
train models, or execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .delivery import DeliveredExpression
from .seeds import SeedEvent


ARCHIVE_VERSION = "0.1.0"


@dataclass(slots=True)
class OutcomeRecord:
    """Observed outcome after an action or expression."""

    outcome_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    expected: dict[str, Any] = field(default_factory=dict)
    observed: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable outcome record."""
        return asdict(self)


@dataclass(slots=True)
class TrainerSignal:
    """Calibration signal produced from an outcome review."""

    signal_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    outcome: OutcomeRecord | None = None
    domain: str | None = None
    weight_delta: float = 0.0
    confidence_delta: float = 0.0
    recommendation: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable trainer signal."""
        return asdict(self)


@dataclass(slots=True)
class FailedPathRecord:
    """Path that should be remembered as ineffective or unsafe."""

    failed_path_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    path_type: str = "unknown"
    summary: str | None = None
    reason: str | None = None
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable failed path record."""
        return asdict(self)


@dataclass(slots=True)
class ArchiveSnapshot:
    """Compressed archive snapshot for later retrieval or hive learning."""

    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    expression: DeliveredExpression | None = None
    outcome: OutcomeRecord | None = None
    seed_events: list[SeedEvent] = field(default_factory=list)
    trainer_signals: list[TrainerSignal] = field(default_factory=list)
    failed_paths: list[FailedPathRecord] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable archive snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ArchiveTrace:
    """Operator-visible archive/trainer trace."""

    packet_id: str | None = None
    snapshots: list[ArchiveSnapshot] = field(default_factory=list)
    trainer_signals: list[TrainerSignal] = field(default_factory=list)
    failed_paths: list[FailedPathRecord] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable archive trace."""
        return asdict(self)
