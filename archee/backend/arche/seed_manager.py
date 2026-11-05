"""
Seed manager primitives for ARCHEngine.

Seeds represent background hypotheses and watches that may deserve future
attention.

This module records seed lifecycle and activation structure only. It does not
perform reflection, decide attention, mutate memory, assign meaning, authorize
behavior, or execute tasks.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


SEED_MANAGER_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for seed records."""
    return datetime.now(UTC).isoformat()


class SeedKind(str, Enum):
    """Kinds of background seeds."""

    HYPOTHESIS = "hypothesis"
    WATCH = "watch"
    REFLECTION_PROMPT = "reflection_prompt"
    PATTERN_PROBE = "pattern_probe"
    CUSTOM = "custom"


class SeedStatus(str, Enum):
    """Lifecycle state for a seed."""

    DORMANT = "dormant"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    RESOLVED = "resolved"
    REJECTED = "rejected"


@dataclass(slots=True)
class SeedRecord:
    """A background hypothesis or watch."""

    seed_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    kind: SeedKind = SeedKind.CUSTOM
    status: SeedStatus = SeedStatus.DORMANT
    hypothesis: str = ""
    owner: str | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    updated_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed snapshot."""
        return asdict(self)

    def add_evidence(self, evidence: dict[str, Any]) -> dict[str, Any]:
        """Append evidence without resolving the seed."""
        self.evidence.append(dict(evidence))
        self.updated_at = now_utc_iso()
        return self.evidence[-1]


@dataclass(slots=True)
class SeedActivation:
    """Record that a seed was activated for outside processing."""

    activation_id: str = field(default_factory=lambda: str(uuid4()))
    seed_id: str = ""
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed activation snapshot."""
        return asdict(self)


@dataclass(slots=True)
class SeedManager:
    """Inert seed lifecycle surface."""

    manager_id: str = field(default_factory=lambda: str(uuid4()))
    seeds: dict[str, SeedRecord] = field(default_factory=dict)
    activations: list[SeedActivation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable manager snapshot."""
        return {
            "manager_id": self.manager_id,
            "seed_count": len(self.seeds),
            "activation_count": len(self.activations),
            "metadata": dict(self.metadata),
        }

    def add_seed(self, seed: SeedRecord) -> SeedRecord:
        """Register a seed without activating it."""
        self.seeds[seed.seed_id] = seed
        return seed

    def activate(
        self,
        seed_id: str,
        *,
        reason: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> SeedActivation:
        """Activate a seed for outside processing without performing it."""
        seed = self.seeds[seed_id]
        seed.status = SeedStatus.ACTIVE
        seed.updated_at = now_utc_iso()
        activation = SeedActivation(
            seed_id=seed_id,
            reason=reason,
            metadata=dict(metadata or {}),
        )
        self.activations.append(activation)
        return activation

    def suspend(self, seed_id: str, *, reason: str | None = None) -> SeedRecord:
        """Suspend a seed without deleting it."""
        seed = self.seeds[seed_id]
        seed.status = SeedStatus.SUSPENDED
        seed.updated_at = now_utc_iso()
        if reason:
            seed.metadata["suspend_reason"] = reason
        return seed

    def resolve(self, seed_id: str, *, reason: str | None = None) -> SeedRecord:
        """Mark a seed resolved without writing lessons."""
        seed = self.seeds[seed_id]
        seed.status = SeedStatus.RESOLVED
        seed.updated_at = now_utc_iso()
        if reason:
            seed.metadata["resolve_reason"] = reason
        return seed

    def get_seeds(self) -> list[dict[str, Any]]:
        """Return seeds for operator-visible diagnostics."""
        return [seed.as_dict() for seed in self.seeds.values()]

    def get_activations(self) -> list[dict[str, Any]]:
        """Return activations for operator-visible diagnostics."""
        return [activation.as_dict() for activation in self.activations]


def create_seed_record(
    name: str,
    *,
    kind: SeedKind = SeedKind.CUSTOM,
    hypothesis: str = "",
    owner: str | None = None,
    evidence: list[dict[str, Any]] | None = None,
    metadata: dict[str, Any] | None = None,
) -> SeedRecord:
    """Create a seed record without registering it."""
    return SeedRecord(
        name=name,
        kind=kind,
        hypothesis=hypothesis,
        owner=owner,
        evidence=[dict(item) for item in (evidence or [])],
        metadata=dict(metadata or {}),
    )


def create_seed_manager(*, metadata: dict[str, Any] | None = None) -> SeedManager:
    """Create an inert seed manager surface."""
    return SeedManager(metadata=dict(metadata or {}))
