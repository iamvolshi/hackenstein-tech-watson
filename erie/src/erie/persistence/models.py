"""Runtime Persistence-domain models.

The Persistence Domain models how runtime state is semantically preserved
across runtime lifecycles. Persistence answers one question:

  How is runtime state semantically preserved across runtime lifecycles?

Persistence models preservation semantics. It never performs persistence,
never writes storage, never reads storage, and never serializes data. A
Persistence aggregate references a Runtime, a Session, and a Context. It owns
references only.

Persistences reference the runtime and engine domains (runtime, session,
context, workflow, orchestration, messaging, governance) but own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
Snapshots, checkpoints, recoveries, and retention express semantic intent only —
they never touch storage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.runtime.models import RuntimeState


class PersistenceRetention(StrEnum):
    """Semantic retention policy.

    Retention expresses intent only — it never deletes or stores data.
    """

    TRANSIENT = "transient"
    SESSION = "session"
    RUNTIME = "runtime"
    PERSISTENT = "persistent"
    ARCHIVED = "archived"


class PersistenceRecoveryKind(StrEnum):
    """Semantic restoration target.

    Recovery is descriptive only — it never restores runtime state.
    """

    LATEST = "latest"
    CHECKPOINT = "checkpoint"
    SNAPSHOT = "snapshot"
    INITIAL = "initial"


@dataclass(frozen=True)
class PersistenceSnapshot:
    """One immutable runtime capture.

    References a runtime snapshot id and a runtime state. No runtime data is
    copied and no serialization is performed.
    """

    snapshot_id: str
    runtime_snapshot_id: str
    runtime_state: RuntimeState
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.snapshot_id or not str(self.snapshot_id).strip():
            raise ValueError("PersistenceSnapshot.snapshot_id is required.")
        if not self.runtime_snapshot_id or not str(self.runtime_snapshot_id).strip():
            raise ValueError(
                "PersistenceSnapshot.runtime_snapshot_id is required."
            )
        if not isinstance(self.runtime_state, RuntimeState):
            raise ValueError(
                f"PersistenceSnapshot.runtime_state is invalid: {self.runtime_state!r}."
            )


@dataclass(frozen=True)
class PersistenceCheckpoint:
    """A semantic recovery point.

    References a persistence snapshot and optionally an orchestration and a
    workflow. Checkpoint ordering is deterministic — checkpoints never imply
    storage.
    """

    checkpoint_id: str
    snapshot_id: str
    sequence: int = 1
    orchestration_id: str | None = None
    workflow_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.checkpoint_id or not str(self.checkpoint_id).strip():
            raise ValueError("PersistenceCheckpoint.checkpoint_id is required.")
        if not self.snapshot_id or not str(self.snapshot_id).strip():
            raise ValueError("PersistenceCheckpoint.snapshot_id is required.")
        if self.sequence < 1:
            raise ValueError(
                f"PersistenceCheckpoint.sequence must be >= 1, got {self.sequence}."
            )


@dataclass(frozen=True)
class PersistenceRecovery:
    """A semantic restoration target.

    Recovery is descriptive only — it never restores runtime state.
    """

    recovery_id: str
    kind: PersistenceRecoveryKind
    target: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.recovery_id or not str(self.recovery_id).strip():
            raise ValueError("PersistenceRecovery.recovery_id is required.")
        if not isinstance(self.kind, PersistenceRecoveryKind):
            raise ValueError(
                f"PersistenceRecovery.kind is invalid: {self.kind!r}."
            )
        if not self.target or not str(self.target).strip():
            raise ValueError("PersistenceRecovery.target is required.")


@dataclass(frozen=True)
class PersistenceSummary:
    """Immutable, derived summary of a persistence model.

    Contains only derived persistence information.
    """

    persistence_id: str = ""
    snapshot_count: int = 0
    checkpoint_count: int = 0
    recovery_count: int = 0
    retention: PersistenceRetention = PersistenceRetention.SESSION
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.retention, PersistenceRetention):
            raise ValueError(
                f"PersistenceSummary.retention is invalid: {self.retention!r}."
            )
        for name in ("snapshot_count", "checkpoint_count", "recovery_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"PersistenceSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class PersistenceIdentity:
    """The deterministic identity bundle for a persistence model.

    ``persistence_id`` is derived from the runtime id + schema version. Never a
    UUID, timestamp, runtime state, or randomness.
    """

    persistence_id: str
    runtime_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Persistence:
    """A complete, immutable representation of semantic preservation.

    References a Runtime, a Session, and a Context. Persistence models
    preservation semantics — it never writes or reads storage and never
    serializes data.
    """

    persistence_id: str
    runtime_id: str
    session_id: str | None = None
    context_id: str | None = None
    retention: PersistenceRetention = PersistenceRetention.SESSION
    snapshots: tuple[PersistenceSnapshot, ...] = ()
    checkpoints: tuple[PersistenceCheckpoint, ...] = ()
    recoveries: tuple[PersistenceRecovery, ...] = ()
    summary: PersistenceSummary = field(default_factory=PersistenceSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.persistence_id


__all__ = [
    "Persistence",
    "PersistenceCheckpoint",
    "PersistenceIdentity",
    "PersistenceRecovery",
    "PersistenceRecoveryKind",
    "PersistenceRetention",
    "PersistenceSnapshot",
    "PersistenceSummary",
]
