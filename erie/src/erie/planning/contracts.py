"""Planning-domain contracts.

Defines engine interfaces only — what the Planning engine requires of any
analysis/storage backend. No implementations.

The Planning engine is the deterministic planning layer. It transforms engine
knowledge into an ordered plan without executing anything and without mutating
the underlying domains.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.assessment.models import Assessment
from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.planning.models import (
    Plan,
    PlanIdentity,
    PlanResult,
    PlanStep,
)
from erie.policy.models import PolicyResult
from erie.reasoning.models import ReasoningResult

__all__ = [
    "PlanningEngine",
    "PlanRepository",
    "PlanValidator",
    "PlanIdentityProvider",
    "build_plan_for_investigation",
    "get_plan",
    "upsert_plan",
    "is_plan_id",
    "canonical_plan_id",
    "PlanIdentity",
]


def is_plan_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a plan id (``plan_`` prefix)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith("plan_")


def canonical_plan_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.planning.identity import canonical_plan_id as _cid

    return _cid(investigation_canonical_id, schema_version=schema_version)


def build_plan_for_investigation(
    engine: "PlanningEngine",
    investigation: Investigation | CanonicalInvestigation,
    *,
    reasoning: ReasoningResult | None = None,
    policy: PolicyResult | None = None,
    assessment: Assessment | None = None,
) -> Plan:
    """Build a deterministic plan for an investigation."""
    return engine.build_plan(
        investigation,
        reasoning=reasoning,
        policy=policy,
        assessment=assessment,
    )


def get_plan(repo: "PlanRepository", plan_id: str) -> Plan | None:
    """Fetch a plan by its deterministic ``plan_`` id."""
    if not is_plan_id(plan_id):
        from erie.planning.exceptions import PlanningIdentityError

        raise PlanningIdentityError(f"{plan_id!r} is not a valid canonical plan id.")
    return repo.get_plan(plan_id)


def upsert_plan(repo: "PlanRepository", plan: Plan) -> Plan:
    """Upsert a plan (idempotent by deterministic canonical id)."""
    return repo.upsert_plan(plan)


@runtime_checkable
class PlanningEngine(Protocol):
    """Analysis backend contract for the ERIE planning layer.

    Implementations must be deterministic: identical inputs must produce
    identical Plans (same plan_id, steps, and ordering).
    """

    @abstractmethod
    def build_plan(
        self,
        investigation: Investigation | CanonicalInvestigation,
        *,
        reasoning: ReasoningResult | None = None,
        policy: PolicyResult | None = None,
        assessment: Assessment | None = None,
    ) -> Plan:
        """Produce a complete deterministic plan for an investigation."""

    @abstractmethod
    def add_step(self, plan: Plan, step: PlanStep) -> Plan:
        """Return a new plan with a step added (immutable)."""

    @abstractmethod
    def order_steps(self, plan: Plan) -> Plan:
        """Return a new plan with steps deterministically ordered."""

    @abstractmethod
    def plan_result(self, plan: Plan) -> PlanResult:
        """Produce the deterministic diagnostic report for a plan."""


@runtime_checkable
class PlanRepository(Protocol):
    """Storage contract the Planning engine requires of any backend.

    All reads are by deterministic plan id.
    """

    @abstractmethod
    def get_plan(self, plan_id: str) -> Plan | None:
        """Return the plan with ``plan_`` id, or None."""

    @abstractmethod
    def upsert_plan(self, plan: Plan) -> Plan:
        """Insert or replace ``plan`` (idempotent by plan id)."""

    @abstractmethod
    def get_plan_by_investigation(
        self, investigation_canonical_id: str
    ) -> Plan | None:
        """Return the plan for an investigation canonical id, or None."""


@runtime_checkable
class PlanValidator(Protocol):
    """Validation contract for plan objects."""

    @abstractmethod
    def validate_plan(self, plan: Plan) -> bool:
        """Return True if the plan passes engine validation."""

    @abstractmethod
    def validate_dependencies(self, plan: Plan) -> bool:
        """Return True if the plan's dependencies are consistent."""


@runtime_checkable
class PlanIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for plans."""

    @abstractmethod
    def canonical_plan_id(
        self, investigation_canonical_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic plan id from investigation canonical id."""
