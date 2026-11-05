"""Coordination-domain contracts.

Defines engine interfaces only — what the Coordination engine requires of any
storage/state backend. No implementations.

The Coordination engine models how multiple engine objects cooperate toward a
shared objective. It organizes and synchronizes state; it never performs or
schedules work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationIdentity,
    CoordinationMember,
    CoordinationObjectiveKind,
    CoordinationState,
    CoordinationSummary,
)

__all__ = [
    "CoordinationEngine",
    "CoordinationRepository",
    "CoordinationValidator",
    "CoordinationIdentityProvider",
    "create_coordination_for_objective",
    "get_coordination",
    "upsert_coordination",
    "is_coordination_id",
    "canonical_coordination_id",
    "CoordinationIdentity",
]


def is_coordination_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a coordination id (``coordination_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("coordination_")


def canonical_coordination_id(
    objective_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.coordination.identity import canonical_coordination_id as _cid

    return _cid(objective_id, schema_version=schema_version)


def create_coordination_for_objective(
    engine: "CoordinationEngine",
    objective_id: str,
    objective_kind: CoordinationObjectiveKind,
) -> Coordination:
    """Create a deterministic coordination for a shared objective."""
    return engine.create_coordination(objective_id, objective_kind)


def get_coordination(
    repo: "CoordinationRepository", coordination_id: str
) -> Coordination | None:
    """Fetch a coordination by its deterministic ``coordination_`` id."""
    if not is_coordination_id(coordination_id):
        from erie.coordination.exceptions import CoordinationIdentityError

        raise CoordinationIdentityError(
            f"{coordination_id!r} is not a valid canonical coordination id."
        )
    return repo.get_coordination(coordination_id)


def upsert_coordination(
    repo: "CoordinationRepository", coordination: Coordination
) -> Coordination:
    """Upsert a coordination (idempotent by deterministic canonical id)."""
    return repo.upsert_coordination(coordination)


@runtime_checkable
class CoordinationEngine(Protocol):
    """State backend contract for the ERIE coordination layer.

    Implementations must be deterministic: identical inputs must produce
    identical Coordinations (same coordination_id and derived summary).
    """

    @abstractmethod
    def create_coordination(
        self,
        objective_id: str,
        objective_kind: CoordinationObjectiveKind,
    ) -> Coordination:
        """Create a deterministic coordination for a shared objective."""

    @abstractmethod
    def add_member(
        self, coordination: Coordination, member: CoordinationMember
    ) -> Coordination:
        """Return a new coordination with a member added (immutable)."""

    @abstractmethod
    def add_dependency(
        self, coordination: Coordination, dependency: CoordinationDependency
    ) -> Coordination:
        """Return a new coordination with a dependency added."""

    @abstractmethod
    def change_state(
        self, coordination: Coordination, state: CoordinationState
    ) -> Coordination:
        """Return a new coordination advanced to a state."""

    @abstractmethod
    def derive_summary(self, coordination: Coordination) -> CoordinationSummary:
        """Derive the immutable coordination summary."""


@runtime_checkable
class CoordinationRepository(Protocol):
    """Storage contract the Coordination engine requires of any backend.

    All reads are by deterministic coordination id.
    """

    @abstractmethod
    def get_coordination(self, coordination_id: str) -> Coordination | None:
        """Return the coordination with ``coordination_`` id, or None."""

    @abstractmethod
    def upsert_coordination(self, coordination: Coordination) -> Coordination:
        """Insert or replace ``coordination`` (idempotent by coordination id)."""

    @abstractmethod
    def get_coordination_by_objective(self, objective_id: str) -> Coordination | None:
        """Return the coordination for an objective id, or None."""


@runtime_checkable
class CoordinationValidator(Protocol):
    """Validation contract for coordination objects."""

    @abstractmethod
    def validate_coordination(self, coordination: Coordination) -> bool:
        """Return True if the coordination passes engine validation."""

    @abstractmethod
    def validate_member(self, member: CoordinationMember) -> bool:
        """Return True if the member is valid."""


@runtime_checkable
class CoordinationIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for coordinations."""

    @abstractmethod
    def canonical_coordination_id(
        self, objective_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic coordination id from objective id."""
