"""
Audit primitives for ARCHEngine.

Audit preserves accountability evidence after behavior, security, execution, and
outcome surfaces have produced records. It answers whether a behavior appears
justified from available evidence. It does not authorize behavior, execute
effects, mutate memory, write archives, govern policy, train models, or become
the Tribunal.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


AUDIT_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for audit-continent records."""
    return datetime.now(UTC).isoformat()


class AuditAspect(str, Enum):
    """Evidence aspect captured by an audit record."""

    AUTHORITY = "authority"
    RISK = "risk"
    TRUST = "trust"
    COHERENCE = "coherence"
    POLICY = "policy"
    GATE = "gate"
    EXECUTION = "execution"
    OUTCOME = "outcome"
    CONFIDENCE = "confidence"
    CUSTOM = "custom"


class AuditJudgment(str, Enum):
    """Passive audit judgment over available evidence."""

    JUSTIFIED = "justified"
    QUESTIONABLE = "questionable"
    UNJUSTIFIED = "unjustified"
    INCONCLUSIVE = "inconclusive"


@dataclass(slots=True)
class AuditObservation:
    """One passive accountability observation.

    Observation values are evidence, not commands. They may be consumed by
    diagnostics, observability, replay, reflection, or trust histories without
    changing behavior directly.
    """

    observation_id: str = field(default_factory=lambda: str(uuid4()))
    aspect: AuditAspect = AuditAspect.CUSTOM
    value: Any = None
    confidence: float = 0.0
    reason: str = ""
    source_id: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable audit observation."""
        return asdict(self)


@dataclass(slots=True)
class AuditRecord:
    """One accountability record for a behavior/execution/outcome chain."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    judgment: AuditJudgment = AuditJudgment.INCONCLUSIVE
    behavior_id: str | None = None
    execution_id: str | None = None
    outcome_id: str | None = None
    observations: list[AuditObservation] = field(default_factory=list)
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable audit record."""
        return asdict(self)

    def add_observation(self, observation: AuditObservation) -> AuditObservation:
        """Append evidence without interpreting or acting on it."""
        self.observations.append(observation)
        return observation


@dataclass(slots=True)
class AuditHistory:
    """Chronological audit history."""

    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[AuditRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable audit history summary."""
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: AuditRecord) -> AuditRecord:
        """Append an audit record without authorizing or governing behavior."""
        self.records.append(record)
        return record

    def by_judgment(self, judgment: AuditJudgment) -> list[AuditRecord]:
        """Return records matching one passive audit judgment."""
        return [record for record in self.records if record.judgment == judgment]

    def by_behavior(self, behavior_id: str) -> list[AuditRecord]:
        """Return records linked to a behavior id."""
        return [record for record in self.records if record.behavior_id == behavior_id]

    def by_outcome(self, outcome_id: str) -> list[AuditRecord]:
        """Return records linked to an outcome id."""
        return [record for record in self.records if record.outcome_id == outcome_id]


@dataclass(slots=True)
class AuditSurface:
    """Passive audit surface.

    The surface records accountability evidence only. It does not decide the
    behavior envelope, invoke security policy, execute effects, or alter outcome
    history.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    history: AuditHistory = field(default_factory=AuditHistory)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable audit surface snapshot."""
        return {
            "surface_id": self.surface_id,
            "history": self.history.as_dict(),
            "metadata": dict(self.metadata),
        }

    def observe(self, record: AuditRecord) -> AuditRecord:
        """Record an audit observation chain without deciding or acting on it."""
        return self.history.append(record)

    def snapshot(self) -> dict[str, Any]:
        """Return an operator-visible audit summary."""
        return self.as_dict()


def create_audit_observation(
    aspect: AuditAspect,
    value: Any = None,
    *,
    confidence: float = 0.0,
    reason: str = "",
    source_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditObservation:
    """Create a passive audit observation."""
    return AuditObservation(
        aspect=aspect,
        value=value,
        confidence=confidence,
        reason=reason,
        source_id=source_id,
        metadata=dict(metadata or {}),
    )


def create_audit_record(
    subject: str,
    *,
    judgment: AuditJudgment = AuditJudgment.INCONCLUSIVE,
    behavior_id: str | None = None,
    execution_id: str | None = None,
    outcome_id: str | None = None,
    observations: list[AuditObservation] | None = None,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> AuditRecord:
    """Create an accountability record without governing behavior."""
    return AuditRecord(
        subject=subject,
        judgment=judgment,
        behavior_id=behavior_id,
        execution_id=execution_id,
        outcome_id=outcome_id,
        observations=list(observations or []),
        reason=reason,
        metadata=dict(metadata or {}),
    )


def create_audit_history(
    *,
    records: list[AuditRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditHistory:
    """Create a chronological audit history."""
    history = AuditHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history


def create_audit_surface(
    *,
    history: AuditHistory | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditSurface:
    """Create a passive audit surface."""
    return AuditSurface(
        history=history or AuditHistory(),
        metadata=dict(metadata or {}),
    )
