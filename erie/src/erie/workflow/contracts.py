"""Workflow-domain contracts.

Defines engine interfaces only — what the Workflow engine requires of any
storage/state backend. No implementations.

The Workflow engine is the first composition capability of Phase II. It composes
Planning and Execution into a deterministic lifecycle; it never performs or
schedules work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.execution.models import Execution
from erie.planning.models import Plan
from erie.workflow.models import (
    Workflow,
    WorkflowIdentity,
    WorkflowProgress,
    WorkflowSummary,
)

__all__ = [
    "WorkflowEngine",
    "WorkflowRepository",
    "WorkflowValidator",
    "WorkflowIdentityProvider",
    "create_workflow_for_plan",
    "get_workflow",
    "upsert_workflow",
    "is_workflow_id",
    "canonical_workflow_id",
    "WorkflowIdentity",
]


def is_workflow_id(wid: str | None) -> bool:
    """True if ``wid`` looks like a workflow id (``workflow_`` prefix)."""
    return bool(wid) and isinstance(wid, str) and wid.startswith("workflow_")


def canonical_workflow_id(
    plan_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.workflow.identity import canonical_workflow_id as _cid

    return _cid(plan_id, schema_version=schema_version)


def create_workflow_for_plan(
    engine: "WorkflowEngine",
    plan: Plan,
) -> Workflow:
    """Create a deterministic workflow from a plan."""
    return engine.create_workflow(plan)


def get_workflow(
    repo: "WorkflowRepository", workflow_id: str
) -> Workflow | None:
    """Fetch a workflow by its deterministic ``workflow_`` id."""
    if not is_workflow_id(workflow_id):
        from erie.workflow.exceptions import WorkflowIdentityError

        raise WorkflowIdentityError(
            f"{workflow_id!r} is not a valid canonical workflow id."
        )
    return repo.get_workflow(workflow_id)


def upsert_workflow(
    repo: "WorkflowRepository", workflow: Workflow
) -> Workflow:
    """Upsert a workflow (idempotent by deterministic canonical id)."""
    return repo.upsert_workflow(workflow)


@runtime_checkable
class WorkflowEngine(Protocol):
    """State backend contract for the ERIE workflow layer.

    Implementations must be deterministic: identical inputs must produce
    identical Workflows (same workflow_id and derived progress/summary).
    """

    @abstractmethod
    def create_workflow(self, plan: Plan) -> Workflow:
        """Create a deterministic workflow from a plan."""

    @abstractmethod
    def attach_execution(self, workflow: Workflow, execution: Execution) -> Workflow:
        """Return a new workflow with an execution attached (immutable)."""

    @abstractmethod
    def derive_progress(self, workflow: Workflow) -> WorkflowProgress:
        """Derive the workflow progress."""

    @abstractmethod
    def derive_summary(self, workflow: Workflow) -> WorkflowSummary:
        """Derive the immutable workflow summary."""


@runtime_checkable
class WorkflowRepository(Protocol):
    """Storage contract the Workflow engine requires of any backend.

    All reads are by deterministic workflow id.
    """

    @abstractmethod
    def get_workflow(self, workflow_id: str) -> Workflow | None:
        """Return the workflow with ``workflow_`` id, or None."""

    @abstractmethod
    def upsert_workflow(self, workflow: Workflow) -> Workflow:
        """Insert or replace ``workflow`` (idempotent by workflow id)."""

    @abstractmethod
    def get_workflow_by_plan(self, plan_id: str) -> Workflow | None:
        """Return the workflow for a plan id, or None."""


@runtime_checkable
class WorkflowValidator(Protocol):
    """Validation contract for workflow objects."""

    @abstractmethod
    def validate_workflow(self, workflow: Workflow) -> bool:
        """Return True if the workflow passes engine validation."""

    @abstractmethod
    def validate_phase_consistency(
        self, phase: object, state: object
    ) -> bool:
        """Return True if the phase/state pair is consistent."""


@runtime_checkable
class WorkflowIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for workflows."""

    @abstractmethod
    def canonical_workflow_id(
        self, plan_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic workflow id from plan id."""
