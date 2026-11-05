"""Governance-domain contracts.

Defines runtime interfaces only — what the Governance layer requires of any
registry/storage backend. No implementations.

Governances consume the Runtime. They define policy — they never enforce
policy, never authorize execution, never invoke agents, and never orchestrate.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.governance.models import (
    Governance,
    GovernanceDecision,
    GovernanceIdentity,
    GovernancePolicy,
    GovernanceRule,
    GovernanceState,
    GovernanceSummary,
)

__all__ = [
    "GovernanceRegistry",
    "GovernanceRepository",
    "GovernanceValidator",
    "GovernanceIdentityProvider",
    "create_governance_for_runtime",
    "get_governance",
    "upsert_governance",
    "is_governance_id",
    "canonical_governance_id",
    "GovernanceIdentity",
]


def is_governance_id(gid: str | None) -> bool:
    """True if ``gid`` looks like a governance id (``governance_``)."""
    return bool(gid) and isinstance(gid, str) and gid.startswith("governance_")


def canonical_governance_id(
    runtime_id: str,
    policy_name: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.governance.identity import canonical_governance_id as _cid

    return _cid(runtime_id, policy_name, schema_version=schema_version)


def create_governance_for_runtime(
    registry: "GovernanceRegistry",
    runtime_id: str,
    policy_name: str,
) -> Governance:
    """Create a deterministic governance for a runtime and policy name."""
    return registry.create_governance(runtime_id, policy_name)


def get_governance(
    repo: "GovernanceRepository", governance_id: str
) -> Governance | None:
    """Fetch a governance by its deterministic ``governance_`` id."""
    if not is_governance_id(governance_id):
        from erie.governance.exceptions import GovernanceIdentityError

        raise GovernanceIdentityError(
            f"{governance_id!r} is not a valid canonical governance id."
        )
    return repo.get_governance(governance_id)


def upsert_governance(
    repo: "GovernanceRepository", governance: Governance
) -> Governance:
    """Upsert a governance (idempotent by deterministic canonical id)."""
    return repo.upsert_governance(governance)


@runtime_checkable
class GovernanceRegistry(Protocol):
    """Registry contract for the ERIE governance layer.

    Implementations must be deterministic: identical inputs must produce
    identical Governances (same governance_id and derived summary).
    """

    @abstractmethod
    def create_governance(
        self, runtime_id: str, policy_name: str
    ) -> Governance:
        """Create a deterministic governance."""

    @abstractmethod
    def add_rule(
        self, governance: Governance, rule: GovernanceRule
    ) -> Governance:
        """Return a new governance with a rule added."""

    @abstractmethod
    def add_policy(
        self, governance: Governance, policy: GovernancePolicy
    ) -> Governance:
        """Return a new governance with a policy added."""

    @abstractmethod
    def record_decision(
        self, governance: Governance, decision: GovernanceDecision
    ) -> Governance:
        """Return a new governance with a decision recorded."""

    @abstractmethod
    def change_state(
        self, governance: Governance, new_state: GovernanceState
    ) -> Governance:
        """Return a new governance in ``new_state``."""

    @abstractmethod
    def derive_summary(self, governance: Governance) -> GovernanceSummary:
        """Derive the immutable governance summary."""


@runtime_checkable
class GovernanceRepository(Protocol):
    """Storage contract the Governance layer requires of any backend.

    All reads are by deterministic governance id.
    """

    @abstractmethod
    def get_governance(self, governance_id: str) -> Governance | None:
        """Return the governance with ``governance_`` id, or None."""

    @abstractmethod
    def upsert_governance(self, governance: Governance) -> Governance:
        """Insert or replace ``governance`` (idempotent by id)."""

    @abstractmethod
    def list_governances(self) -> tuple[Governance, ...]:
        """Return all registered governances."""


@runtime_checkable
class GovernanceValidator(Protocol):
    """Validation contract for governance objects."""

    @abstractmethod
    def validate_governance(self, governance: Governance) -> bool:
        """Return True if the governance passes validation."""

    @abstractmethod
    def validate_rule(self, rule: GovernanceRule) -> bool:
        """Return True if the rule is valid."""


@runtime_checkable
class GovernanceIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for governances."""

    @abstractmethod
    def canonical_governance_id(
        self,
        runtime_id: str,
        policy_name: str,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic governance id from runtime + policy name."""
