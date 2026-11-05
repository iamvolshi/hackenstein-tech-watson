"""Orchestration-domain contracts.

Defines runtime interfaces only — what the Orchestration layer requires of any
registry/storage backend. No implementations.

Orchestrations consume the Runtime. They coordinate semantically — they never
execute workflows, never invoke agents, never schedule work, and never deliver
messages.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.orchestration.models import (
    Orchestration,
    OrchestrationIdentity,
    OrchestrationParticipant,
    OrchestrationStage,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)

__all__ = [
    "OrchestrationRegistry",
    "OrchestrationRepository",
    "OrchestrationValidator",
    "OrchestrationIdentityProvider",
    "create_orchestration_for_workflow",
    "get_orchestration",
    "upsert_orchestration",
    "is_orchestration_id",
    "canonical_orchestration_id",
    "OrchestrationIdentity",
]


def is_orchestration_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an orchestration id (``orchestration_``)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith("orchestration_")


def canonical_orchestration_id(
    runtime_id: str,
    workflow_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.orchestration.identity import canonical_orchestration_id as _cid

    return _cid(runtime_id, workflow_id, schema_version=schema_version)


def create_orchestration_for_workflow(
    registry: "OrchestrationRegistry",
    runtime_id: str,
    workflow_id: str,
) -> Orchestration:
    """Create a deterministic orchestration for a runtime and workflow."""
    return registry.create_orchestration(runtime_id, workflow_id)


def get_orchestration(
    repo: "OrchestrationRepository", orchestration_id: str
) -> Orchestration | None:
    """Fetch an orchestration by its deterministic ``orchestration_`` id."""
    if not is_orchestration_id(orchestration_id):
        from erie.orchestration.exceptions import OrchestrationIdentityError

        raise OrchestrationIdentityError(
            f"{orchestration_id!r} is not a valid canonical orchestration id."
        )
    return repo.get_orchestration(orchestration_id)


def upsert_orchestration(
    repo: "OrchestrationRepository", orchestration: Orchestration
) -> Orchestration:
    """Upsert an orchestration (idempotent by deterministic canonical id)."""
    return repo.upsert_orchestration(orchestration)


@runtime_checkable
class OrchestrationRegistry(Protocol):
    """Registry contract for the ERIE orchestration layer.

    Implementations must be deterministic: identical inputs must produce
    identical Orchestrations (same orchestration_id and derived summary).
    """

    @abstractmethod
    def create_orchestration(
        self, runtime_id: str, workflow_id: str
    ) -> Orchestration:
        """Create a deterministic orchestration."""

    @abstractmethod
    def add_participant(
        self,
        orchestration: Orchestration,
        participant: OrchestrationParticipant,
    ) -> Orchestration:
        """Return a new orchestration with a participant added."""

    @abstractmethod
    def add_stage(
        self, orchestration: Orchestration, stage: OrchestrationStage
    ) -> Orchestration:
        """Return a new orchestration with a stage appended."""

    @abstractmethod
    def transition(
        self,
        orchestration: Orchestration,
        source_stage_id: str,
        destination_stage_id: str,
        rationale: str,
    ) -> Orchestration:
        """Return a new orchestration moved between stages."""

    @abstractmethod
    def change_state(
        self, orchestration: Orchestration, new_state: OrchestrationState
    ) -> Orchestration:
        """Return a new orchestration in ``new_state``."""

    @abstractmethod
    def derive_summary(self, orchestration: Orchestration) -> OrchestrationSummary:
        """Derive the immutable orchestration summary."""


@runtime_checkable
class OrchestrationRepository(Protocol):
    """Storage contract the Orchestration layer requires of any backend.

    All reads are by deterministic orchestration id.
    """

    @abstractmethod
    def get_orchestration(self, orchestration_id: str) -> Orchestration | None:
        """Return the orchestration with ``orchestration_`` id, or None."""

    @abstractmethod
    def upsert_orchestration(self, orchestration: Orchestration) -> Orchestration:
        """Insert or replace ``orchestration`` (idempotent by id)."""

    @abstractmethod
    def list_orchestrations(self) -> tuple[Orchestration, ...]:
        """Return all registered orchestrations."""


@runtime_checkable
class OrchestrationValidator(Protocol):
    """Validation contract for orchestration objects."""

    @abstractmethod
    def validate_orchestration(self, orchestration: Orchestration) -> bool:
        """Return True if the orchestration passes validation."""

    @abstractmethod
    def validate_transition(self, transition: OrchestrationTransition) -> bool:
        """Return True if the transition is valid."""


@runtime_checkable
class OrchestrationIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for orchestrations."""

    @abstractmethod
    def canonical_orchestration_id(
        self,
        runtime_id: str,
        workflow_id: str,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic orchestration id from runtime + workflow."""
