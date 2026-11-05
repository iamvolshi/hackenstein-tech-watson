"""Delegation-domain contracts.

Defines runtime interfaces only — what the Delegation layer requires of any
registry/storage backend. No implementations.

Delegations consume the Runtime. They assign responsibility only — they never
execute work, never invoke agents, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationIdentity,
    DelegationSummary,
)

__all__ = [
    "DelegationRegistry",
    "DelegationRepository",
    "DelegationValidator",
    "DelegationIdentityProvider",
    "create_delegation_between",
    "get_delegation",
    "upsert_delegation",
    "is_delegation_id",
    "canonical_delegation_id",
    "DelegationIdentity",
]


def is_delegation_id(did: str | None) -> bool:
    """True if ``did`` looks like a delegation id (``delegation_`` prefix)."""
    return bool(did) and isinstance(did, str) and did.startswith("delegation_")


def canonical_delegation_id(
    source_id: str,
    target_id: str,
    assignment_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.delegation.identity import canonical_delegation_id as _cid

    return _cid(
        source_id,
        target_id,
        assignment_reference,
        schema_version=schema_version,
    )


def create_delegation_between(
    registry: "DelegationRegistry",
    source_id: str,
    target_id: str,
    assignment: DelegationAssignment,
) -> Delegation:
    """Create a deterministic delegation transferring responsibility."""
    return registry.create_delegation(source_id, target_id, assignment)


def get_delegation(
    repo: "DelegationRepository", delegation_id: str
) -> Delegation | None:
    """Fetch a delegation by its deterministic ``delegation_`` id."""
    if not is_delegation_id(delegation_id):
        from erie.delegation.exceptions import DelegationIdentityError

        raise DelegationIdentityError(
            f"{delegation_id!r} is not a valid canonical delegation id."
        )
    return repo.get_delegation(delegation_id)


def upsert_delegation(
    repo: "DelegationRepository", delegation: Delegation
) -> Delegation:
    """Upsert a delegation (idempotent by deterministic canonical id)."""
    return repo.upsert_delegation(delegation)


@runtime_checkable
class DelegationRegistry(Protocol):
    """Registry contract for the ERIE delegation layer.

    Implementations must be deterministic: identical inputs must produce
    identical Delegations (same delegation_id and derived summary).
    """

    @abstractmethod
    def create_delegation(
        self,
        source_id: str,
        target_id: str,
        assignment: DelegationAssignment,
    ) -> Delegation:
        """Create a deterministic delegation transferring responsibility."""

    @abstractmethod
    def accept(self, delegation: Delegation) -> Delegation:
        """Return a new delegation accepted by the target."""

    @abstractmethod
    def decline(self, delegation: Delegation) -> Delegation:
        """Return a new delegation declined by the target."""

    @abstractmethod
    def withdraw(self, delegation: Delegation) -> Delegation:
        """Return a new delegation withdrawn by the source."""

    @abstractmethod
    def complete(self, delegation: Delegation) -> Delegation:
        """Return a new delegation completed by the target."""

    @abstractmethod
    def append_chain(self, delegation: Delegation, new_owner: str) -> Delegation:
        """Return a new delegation whose chain is extended onward."""

    @abstractmethod
    def derive_summary(self, delegation: Delegation) -> DelegationSummary:
        """Derive the immutable delegation summary."""


@runtime_checkable
class DelegationRepository(Protocol):
    """Storage contract the Delegation layer requires of any backend.

    All reads are by deterministic delegation id.
    """

    @abstractmethod
    def get_delegation(self, delegation_id: str) -> Delegation | None:
        """Return the delegation with ``delegation_`` id, or None."""

    @abstractmethod
    def upsert_delegation(self, delegation: Delegation) -> Delegation:
        """Insert or replace ``delegation`` (idempotent by delegation id)."""

    @abstractmethod
    def list_delegations(self) -> tuple[Delegation, ...]:
        """Return all registered delegations."""


@runtime_checkable
class DelegationValidator(Protocol):
    """Validation contract for delegation objects."""

    @abstractmethod
    def validate_delegation(self, delegation: Delegation) -> bool:
        """Return True if the delegation passes validation."""

    @abstractmethod
    def validate_assignment(self, assignment: DelegationAssignment) -> bool:
        """Return True if the assignment is valid."""


@runtime_checkable
class DelegationIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for delegations."""

    @abstractmethod
    def canonical_delegation_id(
        self,
        source_id: str,
        target_id: str,
        assignment_reference: str,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic delegation id from source + target + reference."""
