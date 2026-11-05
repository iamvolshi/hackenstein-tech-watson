"""Execution-domain validation.

Engine invariants only. No infrastructure validation, no queue/scheduler/worker
checks. Validation recomputes deterministic identity and checks structural
invariants: valid state transitions, outcome consistency, result consistency,
summary consistency, and immutable identity.

Terminal states (completed, failed, cancelled) are never regressed — a terminal
execution step has no outgoing transitions. No automatic retries exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.execution.identity import (
    canonical_execution_id as _canonical_execution_id,
)
from erie.execution.identity import (
    normalize_plan_id,
)
from erie.execution.models import (
    Execution,
    ExecutionIdentity,
    ExecutionOutcome,
    ExecutionResult,
    ExecutionState,
    ExecutionStep,
    ExecutionSummary,
)

__all__ = [
    "VALID_TRANSITIONS",
    "OUTCOMES_FOR_STATE",
    "ValidationIssue",
    "ValidationResult",
    "is_valid_transition",
    "validate_state_transition",
    "validate_execution",
    "validate_execution_identity",
    "validate_execution_step",
    "validate_execution_result",
    "validate_execution_summary",
]


# Valid state transitions. Terminal states have no outgoing transitions and are
# never regressed (mirrors CHRONOS_LIFECYCLE terminal invariants).
VALID_TRANSITIONS: dict[ExecutionState, frozenset[ExecutionState]] = {
    ExecutionState.PENDING: frozenset({ExecutionState.READY, ExecutionState.RUNNING, ExecutionState.BLOCKED, ExecutionState.CANCELLED}),
    ExecutionState.READY: frozenset({ExecutionState.RUNNING, ExecutionState.BLOCKED, ExecutionState.PAUSED, ExecutionState.CANCELLED}),
    ExecutionState.RUNNING: frozenset({ExecutionState.COMPLETED, ExecutionState.FAILED, ExecutionState.PAUSED, ExecutionState.BLOCKED}),
    ExecutionState.BLOCKED: frozenset({ExecutionState.READY, ExecutionState.PENDING, ExecutionState.RUNNING, ExecutionState.CANCELLED}),
    ExecutionState.PAUSED: frozenset({ExecutionState.RUNNING, ExecutionState.CANCELLED}),
    ExecutionState.COMPLETED: frozenset(),
    ExecutionState.FAILED: frozenset(),
    ExecutionState.CANCELLED: frozenset(),
}

# Outcomes permitted for each state. Non-terminal states have no outcome yet.
OUTCOMES_FOR_STATE: dict[ExecutionState, frozenset[ExecutionOutcome]] = {
    ExecutionState.COMPLETED: frozenset(
        {ExecutionOutcome.SUCCESS, ExecutionOutcome.PARTIAL_SUCCESS, ExecutionOutcome.SKIPPED}
    ),
    ExecutionState.FAILED: frozenset({ExecutionOutcome.FAILURE}),
    ExecutionState.CANCELLED: frozenset({ExecutionOutcome.CANCELLED}),
    ExecutionState.PENDING: frozenset(),
    ExecutionState.READY: frozenset(),
    ExecutionState.RUNNING: frozenset(),
    ExecutionState.BLOCKED: frozenset(),
    ExecutionState.PAUSED: frozenset(),
}

_TERMINAL_STATES = frozenset(
    {ExecutionState.COMPLETED, ExecutionState.FAILED, ExecutionState.CANCELLED}
)


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an execution object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def is_valid_transition(
    current: ExecutionState, next_state: ExecutionState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    return (
        isinstance(current, ExecutionState)
        and isinstance(next_state, ExecutionState)
        and next_state in VALID_TRANSITIONS[current]
    )


def validate_state_transition(
    current: ExecutionState, next_state: ExecutionState
) -> ValidationResult:
    """Validate a single state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, ExecutionState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, ExecutionState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_execution_identity(identity: ExecutionIdentity | None) -> ValidationResult:
    """Validate engine invariants of an :class:`ExecutionIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ExecutionIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.execution_id or not identity.execution_id.startswith("execution_"):
        issues.append(
            _issue("invalid_execution_id", "execution_id must be an 'execution_' id.")
        )

    if not identity.plan_id or not str(identity.plan_id).strip():
        issues.append(_issue("missing_plan_id", "plan_id must be non-empty."))

    if normalize_plan_id(identity.plan_id):
        expected = _canonical_execution_id(
            identity.plan_id, schema_version=identity.schema_version
        )
        if identity.execution_id != expected:
            issues.append(
                _issue(
                    "execution_id_mismatch",
                    f"execution_id {identity.execution_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_execution_step(step: ExecutionStep | None) -> ValidationResult:
    """Validate an :class:`ExecutionStep`: id, state, outcome, attempt bounds."""
    if step is None:
        return ValidationResult.fail(
            _issue("missing_step", "ExecutionStep must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not step.step_id or not str(step.step_id).strip():
        issues.append(_issue("missing_step_id", "ExecutionStep.step_id is required."))

    if not isinstance(step.state, ExecutionState):
        issues.append(_issue("invalid_state", f"Unknown state {step.state!r}."))

    if step.outcome is not None and not isinstance(step.outcome, ExecutionOutcome):
        issues.append(_issue("invalid_outcome", f"Unknown outcome {step.outcome!r}."))

    if isinstance(step.outcome, ExecutionOutcome) and isinstance(step.state, ExecutionState):
        allowed = OUTCOMES_FOR_STATE[step.state]
        if step.outcome not in allowed:
            issues.append(
                _issue(
                    "inconsistent_outcome",
                    f"Outcome {step.outcome.value} is not valid for state {step.state.value}.",
                )
            )

    if step.attempt_count < 0:
        issues.append(
            _issue(
                "negative_attempt_count",
                f"attempt_count must be non-negative, got {step.attempt_count}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_execution_result(
    result: ExecutionResult | None,
    step_ids: tuple[str, ...] | None = None,
) -> ValidationResult:
    """Validate an :class:`ExecutionResult` partition of an execution's steps."""
    if result is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    sets: dict[str, tuple[str, ...]] = {
        "completed": result.completed_steps,
        "remaining": result.remaining_steps,
        "blocked": result.blocked_steps,
        "failed": result.failed_steps,
        "cancelled": result.cancelled_steps,
    }
    seen: set[str] = set()
    for name, ids in sets.items():
        for step_id in ids:
            if step_id in seen:
                issues.append(
                    _issue(
                        "duplicate_step_in_result",
                        f"Step {step_id!r} appears in more than one result set.",
                    )
                )
            seen.add(step_id)

    if step_ids is not None:
        expected = set(step_ids)
        if seen != expected:
            issues.append(
                _issue(
                    "result_partition_mismatch",
                    "Result sets must partition exactly the execution steps.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_execution_summary(summary: ExecutionSummary | None) -> ValidationResult:
    """Validate an :class:`ExecutionSummary`: bounds and state/outcome validity."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.completion_percentage < 0.0 or summary.completion_percentage > 100.0:
        issues.append(
            _issue(
                "completion_out_of_range",
                f"completion_percentage must be in [0, 100], got {summary.completion_percentage}.",
            )
        )

    if not isinstance(summary.current_state, ExecutionState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    if summary.overall_outcome is not None and not isinstance(summary.overall_outcome, ExecutionOutcome):
        issues.append(
            _issue(
                "invalid_outcome",
                f"Unknown outcome {summary.overall_outcome!r}.",
            )
        )

    for name in (
        "successful_steps",
        "failed_steps",
        "blocked_steps",
        "cancelled_steps",
        "remaining_steps",
        "total_steps",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"ExecutionSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_execution(execution: Execution | None) -> ValidationResult:
    """Validate an :class:`Execution`: identity, steps, result, summary."""
    if execution is None:
        return ValidationResult.fail(
            _issue("missing_execution", "Execution must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not execution.execution_id or not execution.execution_id.startswith("execution_"):
        issues.append(
            _issue("invalid_execution_id", "execution_id must be an 'execution_' id.")
        )

    if not execution.plan_id or not str(execution.plan_id).strip():
        issues.append(_issue("missing_plan_id", "plan_id must be non-empty."))

    if normalize_plan_id(execution.plan_id):
        expected = _canonical_execution_id(
            execution.plan_id, schema_version=execution.schema_version
        )
        if execution.execution_id != expected:
            issues.append(
                _issue(
                    "execution_id_mismatch",
                    f"execution_id {execution.execution_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(execution.state, ExecutionState):
        issues.append(_issue("invalid_state", f"Unknown state {execution.state!r}."))

    if execution.outcome is not None and not isinstance(execution.outcome, ExecutionOutcome):
        issues.append(
            _issue("invalid_outcome", f"Unknown outcome {execution.outcome!r}.")
        )

    if isinstance(execution.outcome, ExecutionOutcome) and isinstance(execution.state, ExecutionState):
        allowed = OUTCOMES_FOR_STATE[execution.state]
        if execution.outcome not in allowed:
            issues.append(
                _issue(
                    "inconsistent_outcome",
                    f"Outcome {execution.outcome.value} is not valid for state {execution.state.value}.",
                )
            )

    # Step integrity.
    step_ids: set[str] = set()
    for i, step in enumerate(execution.steps):
        step_result = validate_execution_step(step)
        for issue in step_result.issues:
            issues.append(_issue(issue.code, f"Step {i}: {issue.message}"))
        if step.step_id in step_ids:
            issues.append(
                _issue("duplicate_step_id", f"Duplicate step_id {step.step_id!r}.")
            )
        step_ids.add(step.step_id)

    # Result consistency.
    result_result = validate_execution_result(execution.result, tuple(step_ids))
    for issue in result_result.issues:
        issues.append(issue)

    # Summary consistency.
    summary_result = validate_execution_summary(execution.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
