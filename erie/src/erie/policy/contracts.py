"""Policy-domain contracts.

Defines engine interfaces only — what the Policy engine requires of any
storage/evaluation backend. No implementations.

The Policy engine is the deterministic rules layer. It governs how every
engine domain evaluates information without mutating the underlying domains.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Any, Protocol, runtime_checkable

from erie.policy.exceptions import (
    PolicyIdentityError,
)
from erie.policy.models import (
    Policy,
    PolicyResult,
    PolicySet,
)

__all__ = [
    "PolicyEngine",
    "PolicyRepository",
    "PolicyValidator",
    "PolicyIdentityProvider",
    "evaluate_policy",
    "evaluate_policy_set",
    "get_policy",
    "upsert_policy",
    "is_policy_id",
    "canonical_policy_id",
]


def is_policy_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a policy id (``policy_`` prefix)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith("policy_")


def canonical_policy_id(
    policy_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.policy.identity import canonical_policy_id as _cid

    return _cid(policy_id, schema_version=schema_version)


def get_policy(repo: "PolicyRepository", pid: str) -> Policy | None:
    """Fetch a policy by its canonical ``policy_`` id."""
    if not is_policy_id(pid):
        raise PolicyIdentityError(f"{pid!r} is not a valid canonical policy id.")
    return repo.get_policy(pid)


def upsert_policy(repo: "PolicyRepository", policy: Policy) -> Policy:
    """Upsert a policy (idempotent by deterministic canonical id)."""
    return repo.upsert_policy(policy)


def evaluate_policy(
    engine: "PolicyEngine",
    policy: Policy,
    target: Any,
) -> PolicyResult:
    """Evaluate a policy against a target, producing a deterministic PolicyResult."""
    return engine.evaluate_policy(policy, target)


def evaluate_policy_set(
    engine: "PolicyEngine",
    policy_set: PolicySet,
    target: Any,
) -> PolicyResult:
    """Evaluate a policy set against a target, producing a deterministic PolicyResult."""
    return engine.evaluate_policy_set(policy_set, target)


@runtime_checkable
class PolicyRepository(Protocol):
    """Storage contract the Policy engine requires of any backend.

    All reads are by deterministic canonical id. All writes upsert.
    """

    @abstractmethod
    def get_policy(self, canonical_id: str) -> Policy | None:
        """Return the policy with ``policy_`` id, or None."""
        ...

    @abstractmethod
    def upsert_policy(self, policy: Policy) -> Policy:
        """Insert or replace ``policy`` (idempotent by canonical id)."""
        ...

    @abstractmethod
    def get_policy_set(self, canonical_id: str) -> PolicySet | None:
        """Return the policy set with ``policy_set_`` id, or None."""
        ...

    @abstractmethod
    def upsert_policy_set(self, policy_set: PolicySet) -> PolicySet:
        """Insert or replace the policy set."""
        ...


@runtime_checkable
class PolicyEngine(Protocol):
    """Evaluation backend contract for the ERIE policy layer.

    Implementations must be deterministic: identical inputs must produce
    identical PolicyResults (same result_id).
    """

    @abstractmethod
    def evaluate_policy(self, policy: Policy, target: Any) -> PolicyResult:
        """Evaluate a single policy against a target."""

    @abstractmethod
    def evaluate_policy_set(self, policy_set: PolicySet, target: Any) -> PolicyResult:
        """Evaluate a policy set against a target."""

    @abstractmethod
    def apply_threshold(self, threshold: Any, actual: float) -> tuple[str, str]:
        """Evaluate a threshold against an actual value."""

    @abstractmethod
    def combine_policies(self, policies: tuple[Policy, ...]) -> Policy:
        """Combine multiple policies into a single effective policy."""


@runtime_checkable
class PolicyValidator(Protocol):
    """Validation contract for policy objects."""

    @abstractmethod
    def validate_policy(self, policy: Policy) -> bool:
        """Return True if the policy passes engine validation."""

    @abstractmethod
    def validate_policy_set(self, policy_set: PolicySet) -> bool:
        """Return True if the policy set passes validation."""

    @abstractmethod
    def validate_threshold(self, threshold: Any) -> bool:
        """Return True if the threshold is valid."""


@runtime_checkable
class PolicyIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity generation for policies."""

    @abstractmethod
    def canonical_policy_id(
        self, policy_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic canonical id for a policy_id."""

    @abstractmethod
    def canonical_set_id(
        self, set_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic canonical id for a set_id."""

    @abstractmethod
    def normalize_policy_id(self, pid: str | None) -> str:
        """Normalize a policy id for identity derivation."""