"""Workflow-domain models.

The Workflow Domain composes Planning and Execution into a complete lifecycle.
A Workflow owns one Plan, zero or one Execution, a current phase, a current
state, immutable history, and derived progress.

Workflow represents work — it never performs it. It never schedules execution
and never invokes agents. Workflow composes the engine domains; it never
duplicates them.

All models are frozen dataclasses with ``__post_init__`` bounds checking. The
engine never generates timestamps; all history markers are caller-supplied.
Identity never depends on UUIDs, runtime state, or storage ids.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.execution.models import Execution, ExecutionOutcome, ExecutionState
from erie.planning.models import Plan


class WorkflowPhase(StrEnum):
    """Semantic lifecycle phase of a workflow.

    These are semantic phases — not orchestration.
    """

    PLANNED = "planned"
    READY = "ready"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowState(StrEnum):
    """Descriptive current state of a workflow.

    A state always maps to exactly one phase; ``state`` is the finer-grained
    description, ``phase`` the coarse lifecycle grouping.
    """

    CREATED = "created"
    PLAN_READY = "plan_ready"
    READY_TO_EXECUTE = "ready_to_execute"
    EXECUTION_RUNNING = "execution_running"
    EXECUTION_BLOCKED = "execution_blocked"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class WorkflowHistory:
    """A single immutable lifecycle history entry.

    ``marker`` is caller-supplied (e.g., a timestamp or reference) — the engine
    never generates timestamps.
    """

    entry_id: str
    phase: WorkflowPhase
    state: WorkflowState
    description: str = ""
    marker: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.entry_id or not str(self.entry_id).strip():
            raise ValueError("WorkflowHistory.entry_id is required.")
        if not isinstance(self.phase, WorkflowPhase):
            raise ValueError(f"WorkflowHistory.phase is invalid: {self.phase!r}.")
        if not isinstance(self.state, WorkflowState):
            raise ValueError(f"WorkflowHistory.state is invalid: {self.state!r}.")


@dataclass(frozen=True)
class WorkflowProgress:
    """Derived progress of a workflow.

    Progress is derived from the plan and execution — never authoritative.
    ``completion_percentage`` is a percentage in ``[0, 100]``.
    """

    completion_percentage: float = 0.0
    completed_steps: int = 0
    total_steps: int = 0
    completed_objectives: int = 0
    total_objectives: int = 0
    remaining_steps: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.completion_percentage < 0.0 or self.completion_percentage > 100.0:
            raise ValueError(
                "WorkflowProgress.completion_percentage must be in [0, 100], "
                f"got {self.completion_percentage}."
            )
        for name in (
            "completed_steps",
            "total_steps",
            "completed_objectives",
            "total_objectives",
            "remaining_steps",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"WorkflowProgress.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class WorkflowSummary:
    """Immutable, derived summary of a workflow.

    Contains only derived workflow information.
    """

    workflow_id: str = ""
    phase: WorkflowPhase = WorkflowPhase.PLANNED
    state: WorkflowState = WorkflowState.CREATED
    completion_percentage: float = 0.0
    has_execution: bool = False
    execution_state: ExecutionState | None = None
    overall_outcome: ExecutionOutcome | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.phase, WorkflowPhase):
            raise ValueError(f"WorkflowSummary.phase is invalid: {self.phase!r}.")
        if not isinstance(self.state, WorkflowState):
            raise ValueError(f"WorkflowSummary.state is invalid: {self.state!r}.")
        if self.completion_percentage < 0.0 or self.completion_percentage > 100.0:
            raise ValueError(
                "WorkflowSummary.completion_percentage must be in [0, 100], "
                f"got {self.completion_percentage}."
            )
        if self.execution_state is not None and not isinstance(self.execution_state, ExecutionState):
            raise ValueError(
                f"WorkflowSummary.execution_state is invalid: {self.execution_state!r}."
            )
        if self.overall_outcome is not None and not isinstance(self.overall_outcome, ExecutionOutcome):
            raise ValueError(
                f"WorkflowSummary.overall_outcome is invalid: {self.overall_outcome!r}."
            )


@dataclass(frozen=True)
class WorkflowIdentity:
    """The deterministic identity bundle for a workflow.

    ``workflow_id`` is derived from the plan id + schema version. Never a UUID,
    timestamp, runtime state, or storage id.
    """

    workflow_id: str
    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Workflow:
    """A complete, immutable workflow composing a Plan and an optional Execution.

    The Workflow owns one Plan, zero or one Execution, its current phase and
    state, an immutable history, and derived progress. It owns no work — only
    state.
    """

    workflow_id: str
    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    plan: Plan
    execution: Execution | None = None
    phase: WorkflowPhase = WorkflowPhase.PLANNED
    state: WorkflowState = WorkflowState.CREATED
    history: tuple[WorkflowHistory, ...] = ()
    progress: WorkflowProgress = field(default_factory=WorkflowProgress)
    summary: WorkflowSummary = field(default_factory=WorkflowSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.workflow_id


__all__ = [
    "Workflow",
    "WorkflowHistory",
    "WorkflowIdentity",
    "WorkflowPhase",
    "WorkflowProgress",
    "WorkflowState",
    "WorkflowSummary",
    "Execution",
    "ExecutionOutcome",
    "ExecutionState",
    "Plan",
]
