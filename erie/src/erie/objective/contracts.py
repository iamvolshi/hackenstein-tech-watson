"""Objective-domain contracts.

Defines engine interfaces only — what the Objective engine requires of any
storage/state backend. No implementations.

The Objective engine defines engine intent independently of planning, workflow,
and execution. Objectives define purpose — they never perform work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveIdentity,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveState,
    ObjectiveSummary,
)

__all__ = [
    "ObjectiveEngine",
    "ObjectiveRepository",
    "ObjectiveValidator",
    "ObjectiveIdentityProvider",
    "create_objective_for_investigation",
    "get_objective",
    "upsert_objective",
    "is_objective_id",
    "canonical_objective_id",
    "ObjectiveIdentity",
]


def is_objective_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an objective id (``objective_`` prefix)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith("objective_")


def canonical_objective_id(
    investigation_id: str,
    objective_kind: ObjectiveKind,
    *,
    schema_version: int = 1,
) -> str:
    from erie.objective.identity import canonical_objective_id as _cid

    return _cid(investigation_id, objective_kind, schema_version=schema_version)


def create_objective_for_investigation(
    engine: "ObjectiveEngine",
    investigation_id: str,
    objective_kind: ObjectiveKind,
) -> Objective:
    """Create a deterministic objective for an investigation."""
    return engine.create_objective(investigation_id, objective_kind)


def get_objective(
    repo: "ObjectiveRepository", objective_id: str
) -> Objective | None:
    """Fetch an objective by its deterministic ``objective_`` id."""
    if not is_objective_id(objective_id):
        from erie.objective.exceptions import ObjectiveIdentityError

        raise ObjectiveIdentityError(
            f"{objective_id!r} is not a valid canonical objective id."
        )
    return repo.get_objective(objective_id)


def upsert_objective(
    repo: "ObjectiveRepository", objective: Objective
) -> Objective:
    """Upsert an objective (idempotent by deterministic canonical id)."""
    return repo.upsert_objective(objective)


@runtime_checkable
class ObjectiveEngine(Protocol):
    """State backend contract for the ERIE objective layer.

    Implementations must be deterministic: identical inputs must produce
    identical Objectives (same objective_id and derived summary).
    """

    @abstractmethod
    def create_objective(
        self, investigation_id: str, objective_kind: ObjectiveKind
    ) -> Objective:
        """Create a deterministic objective for an investigation."""

    @abstractmethod
    def link_plan(self, objective: Objective, reference: str) -> Objective:
        """Return a new objective with a plan linked."""

    @abstractmethod
    def link_workflow(self, objective: Objective, reference: str) -> Objective:
        """Return a new objective with a workflow linked."""

    @abstractmethod
    def link_decision(self, objective: Objective, reference: str) -> Objective:
        """Return a new objective with a decision linked."""

    @abstractmethod
    def add_dependency(
        self, objective: Objective, dependency: ObjectiveDependency
    ) -> Objective:
        """Return a new objective with a dependency added."""

    @abstractmethod
    def change_state(
        self, objective: Objective, state: ObjectiveState
    ) -> Objective:
        """Return a new objective advanced to a state."""

    @abstractmethod
    def change_priority(
        self, objective: Objective, priority: ObjectivePriority
    ) -> Objective:
        """Return a new objective with a priority."""

    @abstractmethod
    def derive_summary(self, objective: Objective) -> ObjectiveSummary:
        """Derive the immutable objective summary."""


@runtime_checkable
class ObjectiveRepository(Protocol):
    """Storage contract the Objective engine requires of any backend.

    All reads are by deterministic objective id.
    """

    @abstractmethod
    def get_objective(self, objective_id: str) -> Objective | None:
        """Return the objective with ``objective_`` id, or None."""

    @abstractmethod
    def upsert_objective(self, objective: Objective) -> Objective:
        """Insert or replace ``objective`` (idempotent by objective id)."""

    @abstractmethod
    def get_objectives_by_investigation(
        self, investigation_id: str
    ) -> tuple[Objective, ...]:
        """Return all objectives for an investigation."""


@runtime_checkable
class ObjectiveValidator(Protocol):
    """Validation contract for objective objects."""

    @abstractmethod
    def validate_objective(self, objective: Objective) -> bool:
        """Return True if the objective passes engine validation."""

    @abstractmethod
    def validate_dependency(self, dependency: ObjectiveDependency) -> bool:
        """Return True if the dependency is valid."""


@runtime_checkable
class ObjectiveIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for objectives."""

    @abstractmethod
    def canonical_objective_id(
        self,
        investigation_id: str,
        objective_kind: ObjectiveKind,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic objective id from investigation + kind."""
