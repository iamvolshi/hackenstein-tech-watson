"""Execution-domain models.

The Execution Domain answers one question:

  "Given a Plan, what is the current execution state?"

Execution records progress — it never performs work, never schedules work, and
never invokes agents. It is the canonical state layer between Planning and
future orchestration systems.

All models are frozen dataclasses with ``__post_init__`` bounds checking,
mirroring the planning/reasoning/assessment domain patterns. The engine never
generates timestamps; all marker values are caller-supplied. Identity never
depends on UUIDs, timestamps, runtime state, or storage ids.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ExecutionState(StrEnum):
    """Semantic execution state.

    These are semantic states — they do not trigger behavior.
    """

    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    BLOCKED = "blocked"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExecutionOutcome(StrEnum):
    """Immutable execution outcome.

    Outcomes describe what occurred — they never explain why work was scheduled.
    """

    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILURE = "failure"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class ExecutionStep:
    """The execution state of a referenced PlanStep.

    ``step_id`` references a step in the consumed plan. ``started_at`` and
    ``completed_at`` are caller-supplied markers — the engine never generates
    timestamps. ``attempt_count`` tracks how many times the step was started.
    """

    step_id: str
    state: ExecutionState
    outcome: ExecutionOutcome | None = None
    attempt_count: int = 0
    started_at: str | None = None
    completed_at: str | None = None
    notes: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_id or not str(self.step_id).strip():
            raise ValueError("ExecutionStep.step_id is required.")
        if not isinstance(self.state, ExecutionState):
            raise ValueError(f"ExecutionStep.state is invalid: {self.state!r}.")
        if self.outcome is not None and not isinstance(self.outcome, ExecutionOutcome):
            raise ValueError(f"ExecutionStep.outcome is invalid: {self.outcome!r}.")
        if self.attempt_count < 0:
            raise ValueError(
                f"ExecutionStep.attempt_count must be non-negative, got {self.attempt_count}."
            )


@dataclass(frozen=True)
class ExecutionResult:
    """The derived, accumulated execution result.

    Each set holds step ids. The sets are disjoint and their union equals every
    step in the execution. Results are derived — never authoritative.
    """

    completed_steps: tuple[str, ...] = ()
    remaining_steps: tuple[str, ...] = ()
    blocked_steps: tuple[str, ...] = ()
    failed_steps: tuple[str, ...] = ()
    cancelled_steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionSummary:
    """Immutable, derived summary of an execution.

    Contains only derived execution information: completion percentage, current
    state, overall outcome, and step counts.
    """

    execution_id: str = ""
    completion_percentage: float = 0.0
    current_state: ExecutionState = ExecutionState.PENDING
    overall_outcome: ExecutionOutcome | None = None
    successful_steps: int = 0
    failed_steps: int = 0
    blocked_steps: int = 0
    cancelled_steps: int = 0
    remaining_steps: int = 0
    total_steps: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.completion_percentage < 0.0 or self.completion_percentage > 100.0:
            raise ValueError(
                "ExecutionSummary.completion_percentage must be in [0, 100], "
                f"got {self.completion_percentage}."
            )
        if not isinstance(self.current_state, ExecutionState):
            raise ValueError(
                f"ExecutionSummary.current_state is invalid: {self.current_state!r}."
            )
        if self.overall_outcome is not None and not isinstance(self.overall_outcome, ExecutionOutcome):
            raise ValueError(
                f"ExecutionSummary.overall_outcome is invalid: {self.overall_outcome!r}."
            )
        for name in (
            "successful_steps",
            "failed_steps",
            "blocked_steps",
            "cancelled_steps",
            "remaining_steps",
            "total_steps",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(f"ExecutionSummary.{name} must be non-negative, got {val}.")


@dataclass(frozen=True)
class ExecutionIdentity:
    """The deterministic identity bundle for an execution.

    ``execution_id`` is derived from the plan id + schema version. Never a UUID,
    timestamp, runtime state, or storage id.
    """

    execution_id: str
    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Execution:
    """A complete, immutable record of an execution.

    The Execution tracks the state of every step of a consumed plan, plus the
    derived result and summary. It stores state only — it never performs work.
    """

    execution_id: str
    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    steps: tuple[ExecutionStep, ...] = ()
    state: ExecutionState = ExecutionState.PENDING
    outcome: ExecutionOutcome | None = None
    result: ExecutionResult = field(default_factory=ExecutionResult)
    summary: ExecutionSummary = field(default_factory=ExecutionSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.execution_id


__all__ = [
    "Execution",
    "ExecutionIdentity",
    "ExecutionOutcome",
    "ExecutionResult",
    "ExecutionState",
    "ExecutionStep",
    "ExecutionSummary",
]
