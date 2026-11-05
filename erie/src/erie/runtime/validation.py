"""Runtime-domain validation.

Runtime invariants only. No infrastructure validation, no agent/scheduling
checks. Validation recomputes deterministic identity and checks structural
invariants: valid references, runtime state consistency, snapshot consistency,
and summary consistency.

Terminal states (stopped, failed) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.runtime.identity import (
    canonical_runtime_id as _canonical_runtime_id,
)
from erie.runtime.identity import (
    normalize_session_id,
)
from erie.runtime.models import (
    Runtime,
    RuntimeContext,
    RuntimeExecution,
    RuntimeIdentity,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)

__all__ = [
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "is_valid_state_transition",
    "validate_state_transition",
    "validate_runtime",
    "validate_runtime_identity",
    "validate_runtime_context",
    "validate_runtime_execution",
    "validate_runtime_snapshot",
    "validate_runtime_summary",
]


STATE_TRANSITIONS: dict[RuntimeState, frozenset[RuntimeState]] = {
    RuntimeState.INITIALIZING: frozenset({RuntimeState.READY, RuntimeState.FAILED}),
    RuntimeState.READY: frozenset({RuntimeState.RUNNING, RuntimeState.STOPPING, RuntimeState.FAILED}),
    RuntimeState.RUNNING: frozenset({RuntimeState.PAUSED, RuntimeState.STOPPING, RuntimeState.FAILED}),
    RuntimeState.PAUSED: frozenset({RuntimeState.RUNNING, RuntimeState.STOPPING, RuntimeState.FAILED}),
    RuntimeState.STOPPING: frozenset({RuntimeState.STOPPED, RuntimeState.FAILED}),
    RuntimeState.STOPPED: frozenset(),
    RuntimeState.FAILED: frozenset(),
}


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a runtime object."""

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


def is_valid_state_transition(
    current: RuntimeState, next_state: RuntimeState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    return (
        isinstance(current, RuntimeState)
        and isinstance(next_state, RuntimeState)
        and next_state in STATE_TRANSITIONS[current]
    )


def validate_state_transition(
    current: RuntimeState, next_state: RuntimeState
) -> ValidationResult:
    """Validate a single runtime state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, RuntimeState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, RuntimeState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_state_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(runtime: Runtime) -> RuntimeSummary:
    """Derive the runtime summary deterministically from a runtime."""
    latest = runtime.executions[-1] if runtime.executions else None

    active_workflow = (
        latest.workflow_id
        if latest is not None
        else (runtime.context.workflow_ids[0] if runtime.context.workflow_ids else "")
    )
    active_objective = latest.objective_id if latest is not None else None
    active_strategy = (
        latest.strategy_id
        if latest is not None and latest.strategy_id is not None
        else runtime.context.strategy_id
    )

    return RuntimeSummary(
        runtime_id=runtime.runtime_id,
        state=runtime.state,
        active_workflow=active_workflow,
        active_objective=active_objective,
        active_strategy=active_strategy,
        execution_count=len(runtime.executions),
        snapshot_count=len(runtime.snapshots),
    )


def validate_runtime_identity(identity: RuntimeIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`RuntimeIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "RuntimeIdentity must not be null.")
        )
    if not isinstance(identity, RuntimeIdentity):
        return ValidationResult.fail(
            _issue("invalid_identity_type", "RuntimeIdentity has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not identity.runtime_id or not identity.runtime_id.startswith("runtime_"):
        issues.append(
            _issue("invalid_runtime_id", "runtime_id must be a 'runtime_' id.")
        )

    if not identity.session_id or not str(identity.session_id).strip():
        issues.append(_issue("missing_session_id", "session_id must be non-empty."))

    if normalize_session_id(identity.session_id):
        expected = _canonical_runtime_id(
            identity.session_id, schema_version=identity.schema_version
        )
        if identity.runtime_id != expected:
            issues.append(
                _issue(
                    "runtime_id_mismatch",
                    f"runtime_id {identity.runtime_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_runtime_context(context: RuntimeContext | None) -> ValidationResult:
    """Validate a :class:`RuntimeContext`: id and reference integrity."""
    if context is None:
        return ValidationResult.fail(
            _issue("missing_context", "RuntimeContext must not be null.")
        )
    if not isinstance(context, RuntimeContext):
        return ValidationResult.fail(
            _issue("invalid_context_type", "RuntimeContext has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not context.context_id or not str(context.context_id).strip():
        issues.append(
            _issue("missing_context_id", "RuntimeContext.context_id is required.")
        )

    for name in ("session_reference", "context_reference"):
        value = getattr(context, name)
        if value and not str(value).strip():
            issues.append(
                _issue("invalid_reference", f"RuntimeContext.{name} must be non-empty.")
            )

    for name in ("workflow_ids", "objective_ids"):
        refs = getattr(context, name)
        if not isinstance(refs, tuple):
            issues.append(
                _issue("invalid_reference_collection", f"RuntimeContext.{name} must be a tuple.")
            )
            continue
        for ref in refs:
            if not str(ref).strip():
                issues.append(
                    _issue(
                        "invalid_reference",
                        f"RuntimeContext.{name} must contain non-empty references.",
                    )
                )

    if context.strategy_id is not None and not str(context.strategy_id).strip():
        issues.append(
            _issue(
                "invalid_reference",
                "RuntimeContext.strategy_id must be non-empty when set.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_runtime_execution(
    execution: RuntimeExecution | None,
) -> ValidationResult:
    """Validate a :class:`RuntimeExecution`: id present."""
    if execution is None:
        return ValidationResult.fail(
            _issue("missing_execution", "RuntimeExecution must not be null.")
        )
    if not isinstance(execution, RuntimeExecution):
        return ValidationResult.fail(
            _issue("invalid_execution_type", "RuntimeExecution has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not execution.execution_id or not str(execution.execution_id).strip():
        issues.append(
            _issue(
                "missing_execution_id",
                "RuntimeExecution.execution_id is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_runtime_snapshot(
    snapshot: RuntimeSnapshot | None,
) -> ValidationResult:
    """Validate a :class:`RuntimeSnapshot`: id, state, context."""
    if snapshot is None:
        return ValidationResult.fail(
            _issue("missing_snapshot", "RuntimeSnapshot must not be null.")
        )
    if not isinstance(snapshot, RuntimeSnapshot):
        return ValidationResult.fail(
            _issue("invalid_snapshot_type", "RuntimeSnapshot has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not snapshot.snapshot_id or not str(snapshot.snapshot_id).strip():
        issues.append(
            _issue("missing_snapshot_id", "RuntimeSnapshot.snapshot_id is required.")
        )

    if not isinstance(snapshot.state, RuntimeState):
        issues.append(_issue("invalid_state", f"Unknown state {snapshot.state!r}."))

    context_result = validate_runtime_context(snapshot.context)
    for issue in context_result.issues:
        issues.append(issue)

    if snapshot.execution is not None:
        execution_result = validate_runtime_execution(snapshot.execution)
        for issue in execution_result.issues:
            issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_runtime_summary(summary: RuntimeSummary | None) -> ValidationResult:
    """Validate a :class:`RuntimeSummary`: state and counts."""
    if summary is None:
        return ValidationResult.ok()
    if not isinstance(summary, RuntimeSummary):
        return ValidationResult.fail(
            _issue("invalid_summary_type", "RuntimeSummary has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(summary.state, RuntimeState):
        issues.append(_issue("invalid_state", f"Unknown state {summary.state!r}."))

    for name in ("execution_count", "snapshot_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"RuntimeSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: RuntimeSummary, computed: RuntimeSummary) -> bool:
    return (
        stored.runtime_id == computed.runtime_id
        and stored.state == computed.state
        and stored.active_workflow == computed.active_workflow
        and stored.active_objective == computed.active_objective
        and stored.active_strategy == computed.active_strategy
        and stored.execution_count == computed.execution_count
        and stored.snapshot_count == computed.snapshot_count
    )


def validate_runtime(runtime: Runtime | None) -> ValidationResult:
    """Validate a :class:`Runtime`: identity, context, executions, summary."""
    if runtime is None:
        return ValidationResult.fail(
            _issue("missing_runtime", "Runtime must not be null.")
        )
    if not isinstance(runtime, Runtime):
        return ValidationResult.fail(
            _issue("invalid_runtime_type", "Runtime has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not runtime.runtime_id or not runtime.runtime_id.startswith("runtime_"):
        issues.append(
            _issue("invalid_runtime_id", "runtime_id must be a 'runtime_' id.")
        )

    if not runtime.session_id or not str(runtime.session_id).strip():
        issues.append(_issue("missing_session_id", "session_id must be non-empty."))

    if normalize_session_id(runtime.session_id):
        expected = _canonical_runtime_id(
            runtime.session_id, schema_version=runtime.schema_version
        )
        if runtime.runtime_id != expected:
            issues.append(
                _issue(
                    "runtime_id_mismatch",
                    f"runtime_id {runtime.runtime_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(runtime.state, RuntimeState):
        issues.append(_issue("invalid_state", f"Unknown state {runtime.state!r}."))

    context_result = validate_runtime_context(runtime.context)
    for issue in context_result.issues:
        issues.append(issue)

    executions = runtime.executions
    if not isinstance(executions, tuple):
        issues.append(_issue("invalid_executions", "Runtime.executions must be a tuple."))
        executions = ()

    # Execution integrity: unique ids, workflow referenced by the context.
    execution_ids: set[str] = set()
    for i, execution in enumerate(executions):
        execution_result = validate_runtime_execution(execution)
        for issue in execution_result.issues:
            issues.append(_issue(issue.code, f"Execution {i}: {issue.message}"))
        if not isinstance(execution, RuntimeExecution):
            continue
        if execution.execution_id in execution_ids:
            issues.append(
                _issue(
                    "duplicate_execution_id",
                    f"Duplicate execution_id {execution.execution_id!r}.",
                )
            )
        execution_ids.add(execution.execution_id)
        if (
            isinstance(runtime.context, RuntimeContext)
            and isinstance(runtime.context.workflow_ids, tuple)
            and execution.workflow_id
            and execution.workflow_id not in runtime.context.workflow_ids
        ):
            issues.append(
                _issue(
                    "execution_workflow_not_in_context",
                    "An execution's workflow must be referenced by the runtime context.",
                )
            )

    # Snapshot integrity.
    snapshot_ids: set[str] = set()
    snapshots = runtime.snapshots
    if not isinstance(snapshots, tuple):
        issues.append(_issue("invalid_snapshots", "Runtime.snapshots must be a tuple."))
        snapshots = ()
    for i, snapshot in enumerate(snapshots):
        snapshot_result = validate_runtime_snapshot(snapshot)
        for issue in snapshot_result.issues:
            issues.append(_issue(issue.code, f"Snapshot {i}: {issue.message}"))
        if not isinstance(snapshot, RuntimeSnapshot):
            continue
        if snapshot.snapshot_id in snapshot_ids:
            issues.append(
                _issue(
                    "duplicate_snapshot_id",
                    f"Duplicate snapshot_id {snapshot.snapshot_id!r}.",
                )
            )
        snapshot_ids.add(snapshot.snapshot_id)

    # Summary consistency.
    if (
        isinstance(runtime.context, RuntimeContext)
        and isinstance(runtime.context.workflow_ids, tuple)
        and isinstance(runtime.executions, tuple)
        and isinstance(runtime.snapshots, tuple)
        and all(isinstance(item, RuntimeExecution) for item in executions)
    ):
        computed_summary = compute_summary(runtime)
    else:
        computed_summary = None
    if (
        isinstance(runtime.summary, RuntimeSummary)
        and computed_summary is not None
        and not _summary_fields_match(runtime.summary, computed_summary)
    ):
        issues.append(
            _issue(
                "summary_consistency",
                "Runtime.summary must match the derived summary.",
            )
        )
    summary_result = validate_runtime_summary(runtime.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
