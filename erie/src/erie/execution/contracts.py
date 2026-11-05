"""Execution-domain contracts.

Defines engine interfaces only — what the Execution engine requires of any
storage/state backend. No implementations.

The Execution engine is the canonical state layer between Planning and future
orchestration systems. It records the state and outcome of plan execution; it
never performs or schedules work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionResult,
    ExecutionSummary,
)
from erie.planning.models import Plan

__all__ = [
    "ExecutionEngine",
    "ExecutionRepository",
    "ExecutionValidator",
    "ExecutionIdentityProvider",
    "create_execution_for_plan",
    "get_execution",
    "upsert_execution",
    "is_execution_id",
    "canonical_execution_id",
    "ExecutionIdentity",
]


def is_execution_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an execution id (``execution_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith("execution_")


def canonical_execution_id(
    plan_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.execution.identity import canonical_execution_id as _cid

    return _cid(plan_id, schema_version=schema_version)


def create_execution_for_plan(
    engine: "ExecutionEngine",
    plan: Plan,
) -> Execution:
    """Create a deterministic execution from a plan."""
    return engine.create_execution(plan)


def get_execution(
    repo: "ExecutionRepository", execution_id: str
) -> Execution | None:
    """Fetch an execution by its deterministic ``execution_`` id."""
    if not is_execution_id(execution_id):
        from erie.execution.exceptions import ExecutionIdentityError

        raise ExecutionIdentityError(
            f"{execution_id!r} is not a valid canonical execution id."
        )
    return repo.get_execution(execution_id)


def upsert_execution(
    repo: "ExecutionRepository", execution: Execution
) -> Execution:
    """Upsert an execution (idempotent by deterministic canonical id)."""
    return repo.upsert_execution(execution)


@runtime_checkable
class ExecutionEngine(Protocol):
    """State backend contract for the ERIE execution layer.

    Implementations must be deterministic: identical inputs must produce
    identical Executions (same execution_id and derived result/summary).
    """

    @abstractmethod
    def create_execution(self, plan: Plan) -> Execution:
        """Create a deterministic execution from a plan."""

    @abstractmethod
    def derive_result(self, execution: Execution) -> ExecutionResult:
        """Derive the accumulated execution result."""

    @abstractmethod
    def derive_summary(self, execution: Execution) -> ExecutionSummary:
        """Derive the immutable execution summary."""


@runtime_checkable
class ExecutionRepository(Protocol):
    """Storage contract the Execution engine requires of any backend.

    All reads are by deterministic execution id.
    """

    @abstractmethod
    def get_execution(self, execution_id: str) -> Execution | None:
        """Return the execution with ``execution_`` id, or None."""

    @abstractmethod
    def upsert_execution(self, execution: Execution) -> Execution:
        """Insert or replace ``execution`` (idempotent by execution id)."""

    @abstractmethod
    def get_execution_by_plan(self, plan_id: str) -> Execution | None:
        """Return the execution for a plan id, or None."""


@runtime_checkable
class ExecutionValidator(Protocol):
    """Validation contract for execution objects."""

    @abstractmethod
    def validate_execution(self, execution: Execution) -> bool:
        """Return True if the execution passes engine validation."""

    @abstractmethod
    def validate_state_transition(self, current: object, next_state: object) -> bool:
        """Return True if the state transition is valid."""


@runtime_checkable
class ExecutionIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for executions."""

    @abstractmethod
    def canonical_execution_id(
        self, plan_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic execution id from plan id."""
