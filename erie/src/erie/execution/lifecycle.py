"""Execution-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no queues, no schedulers,
no workers, no agents.

Execution records progress. It never performs work, never schedules work, and
never invokes agents. The engine never generates timestamps — all marker values
are caller-supplied.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.execution.exceptions import (
    ExecutionCompositionError,
    ExecutionIdentityError,
    ExecutionNotFoundError,
    ExecutionStateError,
    ExecutionValidationError,
)
from erie.execution.identity import (
    canonical_execution_id as _canonical_execution_id,
)
from erie.execution.identity import execution_identity
from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionOutcome,
    ExecutionResult,
    ExecutionState,
    ExecutionStep,
    ExecutionSummary,
)
from erie.execution.validation import (
    OUTCOMES_FOR_STATE,
    is_valid_transition,
    validate_execution,
    validate_execution_identity,
    validate_execution_result,
    validate_execution_step,
    validate_execution_summary,
    validate_state_transition,
)
from erie.planning.models import Plan

__all__ = [
    "create_execution",
    "create_identity",
    "update_step",
    "start_step",
    "complete_step",
    "fail_step",
    "cancel_execution",
    "derive_result",
    "derive_summary",
    "validate",
]

_TERMINAL_STATES = frozenset(
    {ExecutionState.COMPLETED, ExecutionState.FAILED, ExecutionState.CANCELLED}
)

_IN_PROGRESS_STATES = frozenset(
    {ExecutionState.PENDING, ExecutionState.READY, ExecutionState.RUNNING, ExecutionState.PAUSED}
)


def create_identity(
    plan: Plan,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic execution_id for a plan.

    Raises :class:`ExecutionIdentityError` if the plan id is missing.
    """
    if not plan.plan_id or not str(plan.plan_id).strip():
        raise ExecutionIdentityError("Plan id is required for execution identity.")
    return _canonical_execution_id(plan.plan_id, schema_version=schema_version)


def _derive_execution_state(steps: tuple[ExecutionStep, ...]) -> ExecutionState:
    """Derive the execution-level state deterministically from step states."""
    if not steps:
        return ExecutionState.PENDING

    states = {step.state for step in steps}
    if ExecutionState.FAILED in states:
        return ExecutionState.FAILED
    if ExecutionState.CANCELLED in states:
        return ExecutionState.CANCELLED
    if states.issubset({ExecutionState.COMPLETED}):
        return ExecutionState.COMPLETED
    if ExecutionState.BLOCKED in states:
        return ExecutionState.BLOCKED
    if ExecutionState.RUNNING in states:
        return ExecutionState.RUNNING
    if ExecutionState.PAUSED in states:
        return ExecutionState.PAUSED
    if ExecutionState.READY in states:
        return ExecutionState.READY
    return ExecutionState.PENDING


def _derive_overall_outcome(
    steps: tuple[ExecutionStep, ...],
) -> ExecutionOutcome | None:
    """Derive the overall execution outcome deterministically from step states."""
    if not steps:
        return None

    outcomes = {step.outcome for step in steps if step.outcome is not None}

    if ExecutionOutcome.FAILURE in outcomes:
        return ExecutionOutcome.FAILURE
    if ExecutionOutcome.CANCELLED in outcomes:
        return ExecutionOutcome.CANCELLED

    if any(step.state not in _TERMINAL_STATES for step in steps):
        return None

    if ExecutionOutcome.PARTIAL_SUCCESS in outcomes:
        return ExecutionOutcome.PARTIAL_SUCCESS
    if ExecutionOutcome.SUCCESS in outcomes or ExecutionOutcome.SKIPPED in outcomes:
        return ExecutionOutcome.SUCCESS
    return None


def derive_result(execution: Execution) -> ExecutionResult:
    """Derive the accumulated :class:`ExecutionResult` for an execution.

    Results are derived — never authoritative.
    """
    if execution is None:
        raise ExecutionCompositionError("Cannot derive a result for None.")

    completed = tuple(
        step.step_id for step in execution.steps if step.state == ExecutionState.COMPLETED
    )
    remaining = tuple(
        step.step_id for step in execution.steps if step.state in _IN_PROGRESS_STATES
    )
    blocked = tuple(
        step.step_id for step in execution.steps if step.state == ExecutionState.BLOCKED
    )
    failed = tuple(
        step.step_id for step in execution.steps if step.state == ExecutionState.FAILED
    )
    cancelled = tuple(
        step.step_id for step in execution.steps if step.state == ExecutionState.CANCELLED
    )

    return ExecutionResult(
        completed_steps=completed,
        remaining_steps=remaining,
        blocked_steps=blocked,
        failed_steps=failed,
        cancelled_steps=cancelled,
    )


def derive_summary(execution: Execution) -> ExecutionSummary:
    """Derive the immutable :class:`ExecutionSummary` for an execution.

    Summary is derived only.
    """
    if execution is None:
        raise ExecutionCompositionError("Cannot derive a summary for None.")

    total = len(execution.steps)
    completed = sum(1 for step in execution.steps if step.state == ExecutionState.COMPLETED)
    percentage = round(completed / total * 100.0, 1) if total else 0.0

    summary = ExecutionSummary(
        execution_id=execution.execution_id,
        completion_percentage=percentage,
        current_state=_derive_execution_state(execution.steps),
        overall_outcome=_derive_overall_outcome(execution.steps),
        successful_steps=sum(
            1 for step in execution.steps if step.outcome == ExecutionOutcome.SUCCESS
        ),
        failed_steps=sum(
            1 for step in execution.steps if step.outcome == ExecutionOutcome.FAILURE
        ),
        blocked_steps=sum(
            1 for step in execution.steps if step.state == ExecutionState.BLOCKED
        ),
        cancelled_steps=sum(
            1 for step in execution.steps if step.state == ExecutionState.CANCELLED
        ),
        remaining_steps=sum(
            1 for step in execution.steps if step.state in _IN_PROGRESS_STATES
        ),
        total_steps=total,
    )

    result = validate_execution_summary(summary)
    if not result.valid:
        raise ExecutionValidationError("; ".join(i.message for i in result.issues))
    return summary


def _finalize(execution: Execution, steps: tuple[ExecutionStep, ...]) -> Execution:
    """Rebuild an execution with derived state, outcome, result, and summary."""
    base = Execution(
        execution_id=execution.execution_id,
        plan_id=execution.plan_id,
        investigation_id=execution.investigation_id,
        investigation_canonical_id=execution.investigation_canonical_id,
        steps=steps,
        state=_derive_execution_state(steps),
        outcome=_derive_overall_outcome(steps),
        result=ExecutionResult(),
        summary=ExecutionSummary(),
        metadata=deepcopy(execution.metadata),
        schema_version=execution.schema_version,
    )

    rebuilt = Execution(
        execution_id=base.execution_id,
        plan_id=base.plan_id,
        investigation_id=base.investigation_id,
        investigation_canonical_id=base.investigation_canonical_id,
        steps=base.steps,
        state=base.state,
        outcome=base.outcome,
        result=derive_result(base),
        summary=derive_summary(base),
        metadata=base.metadata,
        schema_version=base.schema_version,
    )

    result = validate_execution(rebuilt)
    if not result.valid:
        raise ExecutionValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_execution(
    plan: Plan,
    *,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Execution:
    """Create a deterministic :class:`Execution` from a plan.

    One :class:`ExecutionStep` is created per plan step, all ``pending`` with
    zero attempts. The plan is never mutated.
    """
    if plan is None:
        raise ExecutionCompositionError("Cannot create an execution for a None plan.")

    identity = execution_identity(plan, schema_version=schema_version)

    steps = tuple(
        ExecutionStep(step_id=step.step_id, state=ExecutionState.PENDING)
        for step in plan.steps
    )

    execution = Execution(
        execution_id=identity.execution_id,
        plan_id=identity.plan_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        steps=steps,
        state=ExecutionState.PENDING,
        outcome=None,
        result=ExecutionResult(),
        summary=ExecutionSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(execution, steps)


def _find_step(execution: Execution, step_id: str) -> ExecutionStep:
    for step in execution.steps:
        if step.step_id == step_id:
            return step
    raise ExecutionNotFoundError(f"Step {step_id!r} not found in execution.")


def update_step(
    execution: Execution,
    step_id: str,
    *,
    state: ExecutionState | None = None,
    outcome: ExecutionOutcome | None = None,
    attempt_count: int | None = None,
    started_at: str | None = None,
    completed_at: str | None = None,
    notes: str | None = None,
) -> Execution:
    """Return a new :class:`Execution` with a step updated (immutable).

    Only caller-supplied values change; ``None`` means "leave unchanged". State
    transitions are validated: terminal states are never regressed, and
    terminal states require a consistent outcome.
    """
    if execution is None:
        raise ExecutionCompositionError("Cannot update a step on None.")

    target = _find_step(execution, step_id)

    new_state = state if state is not None else target.state
    if state is not None:
        transition = validate_state_transition(target.state, new_state)
        if not transition.valid:
            raise ExecutionStateError("; ".join(i.message for i in transition.issues))

    new_outcome = outcome if outcome is not None else target.outcome
    if new_state in _TERMINAL_STATES and new_outcome is None:
        raise ExecutionStateError(
            f"Terminal state {new_state.value} requires an outcome."
        )
    if new_outcome is not None and new_state not in _TERMINAL_STATES:
        raise ExecutionStateError(
            f"Outcome {new_outcome.value} requires a terminal state."
        )
    if new_outcome is not None and new_outcome not in OUTCOMES_FOR_STATE[new_state]:
        raise ExecutionStateError(
            f"Outcome {new_outcome.value} is not valid for state {new_state.value}."
        )

    new_attempt = attempt_count if attempt_count is not None else target.attempt_count
    if new_attempt < 0:
        raise ExecutionValidationError(
            f"attempt_count must be non-negative, got {new_attempt}."
        )

    new_step = ExecutionStep(
        step_id=step_id,
        state=new_state,
        outcome=new_outcome,
        attempt_count=new_attempt,
        started_at=started_at if started_at is not None else target.started_at,
        completed_at=completed_at if completed_at is not None else target.completed_at,
        notes=notes if notes is not None else target.notes,
        metadata=deepcopy(target.metadata),
    )

    new_steps = tuple(
        new_step if step.step_id == step_id else step for step in execution.steps
    )
    return _finalize(execution, new_steps)


def start_step(
    execution: Execution,
    step_id: str,
    *,
    started_at: str | None = None,
    notes: str | None = None,
) -> Execution:
    """Return a new :class:`Execution` with a step started (immutable).

    Transitions the step to ``running`` and increments its attempt count. The
    ``started_at`` marker is caller-supplied — the engine never generates
    timestamps.
    """
    target = _find_step(execution, step_id)

    if not is_valid_transition(target.state, ExecutionState.RUNNING):
        raise ExecutionStateError(
            f"State {target.state.value} -> running is not a valid transition."
        )

    new_step = ExecutionStep(
        step_id=step_id,
        state=ExecutionState.RUNNING,
        outcome=None,
        attempt_count=target.attempt_count + 1,
        started_at=started_at if started_at is not None else target.started_at,
        completed_at=target.completed_at,
        notes=notes if notes is not None else target.notes,
        metadata=deepcopy(target.metadata),
    )

    new_steps = tuple(
        new_step if step.step_id == step_id else step for step in execution.steps
    )
    return _finalize(execution, new_steps)


def complete_step(
    execution: Execution,
    step_id: str,
    *,
    outcome: ExecutionOutcome = ExecutionOutcome.SUCCESS,
    completed_at: str | None = None,
    notes: str | None = None,
) -> Execution:
    """Return a new :class:`Execution` with a step completed (immutable)."""
    target = _find_step(execution, step_id)

    if not is_valid_transition(target.state, ExecutionState.COMPLETED):
        raise ExecutionStateError(
            f"State {target.state.value} -> completed is not a valid transition."
        )

    if outcome not in OUTCOMES_FOR_STATE[ExecutionState.COMPLETED]:
        raise ExecutionStateError(
            f"Outcome {outcome.value} is not valid for completed steps."
        )

    new_step = ExecutionStep(
        step_id=step_id,
        state=ExecutionState.COMPLETED,
        outcome=outcome,
        attempt_count=target.attempt_count,
        started_at=target.started_at,
        completed_at=completed_at if completed_at is not None else target.completed_at,
        notes=notes if notes is not None else target.notes,
        metadata=deepcopy(target.metadata),
    )

    new_steps = tuple(
        new_step if step.step_id == step_id else step for step in execution.steps
    )
    return _finalize(execution, new_steps)


def fail_step(
    execution: Execution,
    step_id: str,
    *,
    notes: str | None = None,
) -> Execution:
    """Return a new :class:`Execution` with a step failed (immutable)."""
    target = _find_step(execution, step_id)

    if not is_valid_transition(target.state, ExecutionState.FAILED):
        raise ExecutionStateError(
            f"State {target.state.value} -> failed is not a valid transition."
        )

    new_step = ExecutionStep(
        step_id=step_id,
        state=ExecutionState.FAILED,
        outcome=ExecutionOutcome.FAILURE,
        attempt_count=target.attempt_count,
        started_at=target.started_at,
        completed_at=target.completed_at,
        notes=notes if notes is not None else target.notes,
        metadata=deepcopy(target.metadata),
    )

    new_steps = tuple(
        new_step if step.step_id == step_id else step for step in execution.steps
    )
    return _finalize(execution, new_steps)


def cancel_execution(
    execution: Execution,
    *,
    notes: str | None = None,
) -> Execution:
    """Return a new :class:`Execution` with all in-progress steps cancelled.

    Terminal steps keep their state and outcome. No step is regressed.
    """
    if execution is None:
        raise ExecutionCompositionError("Cannot cancel a None execution.")

    new_steps = tuple(
        (
            ExecutionStep(
                step_id=step.step_id,
                state=ExecutionState.CANCELLED,
                outcome=ExecutionOutcome.CANCELLED,
                attempt_count=step.attempt_count,
                started_at=step.started_at,
                completed_at=step.completed_at,
                notes=notes if notes is not None else step.notes,
                metadata=deepcopy(step.metadata),
            )
            if step.state not in _TERMINAL_STATES
            else step
        )
        for step in execution.steps
    )
    return _finalize(execution, new_steps)


def validate(
    obj: (
        Execution
        | ExecutionStep
        | ExecutionResult
        | ExecutionSummary
        | ExecutionIdentity
        | None
    ),
) -> Any:
    """Validate an execution object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.execution.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Execution):
        return validate_execution(obj)
    if isinstance(obj, ExecutionStep):
        return validate_execution_step(obj)
    if isinstance(obj, ExecutionResult):
        return validate_execution_result(obj)
    if isinstance(obj, ExecutionSummary):
        return validate_execution_summary(obj)
    if isinstance(obj, ExecutionIdentity):
        return validate_execution_identity(obj)
    return ValidationResult.ok()
