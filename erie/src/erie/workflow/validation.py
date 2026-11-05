"""Workflow-domain validation.

Engine invariants only. No infrastructure validation, no queue/scheduler/worker
checks. Validation recomputes deterministic identity and checks structural
invariants: phase consistency, execution consistency, progress consistency,
history integrity, and immutable identity.

Terminal phases (completed, failed, cancelled) are never regressed — they have
no outgoing transitions. No automatic retries exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.execution.models import Execution, ExecutionState
from erie.planning.models import Plan
from erie.workflow.identity import (
    canonical_workflow_id as _canonical_workflow_id,
)
from erie.workflow.identity import (
    normalize_plan_id,
)
from erie.workflow.models import (
    Workflow,
    WorkflowHistory,
    WorkflowIdentity,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)

__all__ = [
    "PHASE_TRANSITIONS",
    "STATE_TO_PHASE",
    "ValidationIssue",
    "ValidationResult",
    "compute_progress",
    "compute_summary",
    "is_valid_phase_transition",
    "validate_phase_transition",
    "validate_workflow",
    "validate_workflow_identity",
    "validate_workflow_history",
    "validate_workflow_progress",
    "validate_workflow_summary",
]


PHASE_TRANSITIONS: dict[WorkflowPhase, frozenset[WorkflowPhase]] = {
    WorkflowPhase.PLANNED: frozenset({WorkflowPhase.READY, WorkflowPhase.CANCELLED}),
    WorkflowPhase.READY: frozenset({WorkflowPhase.EXECUTING, WorkflowPhase.PAUSED, WorkflowPhase.CANCELLED}),
    WorkflowPhase.EXECUTING: frozenset({WorkflowPhase.PAUSED, WorkflowPhase.COMPLETED, WorkflowPhase.FAILED, WorkflowPhase.CANCELLED}),
    WorkflowPhase.PAUSED: frozenset({WorkflowPhase.READY, WorkflowPhase.EXECUTING, WorkflowPhase.CANCELLED}),
    WorkflowPhase.COMPLETED: frozenset(),
    WorkflowPhase.FAILED: frozenset(),
    WorkflowPhase.CANCELLED: frozenset(),
}

STATE_TO_PHASE: dict[WorkflowState, WorkflowPhase] = {
    WorkflowState.CREATED: WorkflowPhase.PLANNED,
    WorkflowState.PLAN_READY: WorkflowPhase.PLANNED,
    WorkflowState.READY_TO_EXECUTE: WorkflowPhase.READY,
    WorkflowState.EXECUTION_RUNNING: WorkflowPhase.EXECUTING,
    WorkflowState.EXECUTION_BLOCKED: WorkflowPhase.EXECUTING,
    WorkflowState.PAUSED: WorkflowPhase.PAUSED,
    WorkflowState.COMPLETED: WorkflowPhase.COMPLETED,
    WorkflowState.FAILED: WorkflowPhase.FAILED,
    WorkflowState.CANCELLED: WorkflowPhase.CANCELLED,
}

_TERMINAL_PHASES = frozenset(
    {WorkflowPhase.COMPLETED, WorkflowPhase.FAILED, WorkflowPhase.CANCELLED}
)


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a workflow object."""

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


def is_valid_phase_transition(
    current: WorkflowPhase, next_phase: WorkflowPhase
) -> bool:
    """True if ``next_phase`` is a valid transition from ``current``."""
    return (
        isinstance(current, WorkflowPhase)
        and isinstance(next_phase, WorkflowPhase)
        and next_phase in PHASE_TRANSITIONS[current]
    )


def validate_phase_transition(
    current: WorkflowPhase, next_phase: WorkflowPhase
) -> ValidationResult:
    """Validate a single workflow phase transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, WorkflowPhase):
        issues.append(_issue("invalid_phase", f"Unknown phase {current!r}."))
    if not isinstance(next_phase, WorkflowPhase):
        issues.append(_issue("invalid_phase", f"Unknown phase {next_phase!r}."))

    if not issues and not is_valid_phase_transition(current, next_phase):
        issues.append(
            _issue(
                "invalid_phase_transition",
                f"Phase {current.value} -> {next_phase.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_progress(
    plan: Plan, execution: Execution | None
) -> WorkflowProgress:
    """Derive workflow progress deterministically from a plan and execution."""
    total_steps = len(plan.steps)

    ex_by_id: dict[str, object] = {}
    if execution is not None:
        ex_by_id = {step.step_id: step for step in execution.steps}

    completed_steps = 0
    for step in plan.steps:
        ex_step = ex_by_id.get(step.step_id)
        if ex_step is not None and getattr(ex_step, "state", None) == ExecutionState.COMPLETED:
            completed_steps += 1

    percentage = round(completed_steps / total_steps * 100.0, 1) if total_steps else 0.0

    step_to_objective = {
        step.step_id: step.objective.objective_id for step in plan.steps
    }
    objective_steps: dict[str, list[str]] = {}
    for step_id, objective_id in step_to_objective.items():
        objective_steps.setdefault(objective_id, []).append(step_id)

    completed_ids = {
        step_id
        for step_id, ex_step in ex_by_id.items()
        if getattr(ex_step, "state", None) == ExecutionState.COMPLETED
    }

    completed_objectives = 0
    for objective in plan.objectives:
        step_ids = objective_steps.get(objective.objective_id, ())
        if not step_ids:
            completed_objectives += 1
        elif all(step_id in completed_ids for step_id in step_ids):
            completed_objectives += 1

    return WorkflowProgress(
        completion_percentage=percentage,
        completed_steps=completed_steps,
        total_steps=total_steps,
        completed_objectives=completed_objectives,
        total_objectives=len(plan.objectives),
        remaining_steps=total_steps - completed_steps,
    )


def compute_summary(workflow: Workflow) -> WorkflowSummary:
    """Derive the workflow summary deterministically from a workflow."""
    progress = compute_progress(workflow.plan, workflow.execution)
    return WorkflowSummary(
        workflow_id=workflow.workflow_id,
        phase=workflow.phase,
        state=workflow.state,
        completion_percentage=progress.completion_percentage,
        has_execution=workflow.execution is not None,
        execution_state=workflow.execution.state if workflow.execution is not None else None,
        overall_outcome=workflow.execution.outcome if workflow.execution is not None else None,
    )


def validate_workflow_identity(identity: WorkflowIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`WorkflowIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "WorkflowIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.workflow_id or not identity.workflow_id.startswith("workflow_"):
        issues.append(
            _issue("invalid_workflow_id", "workflow_id must be a 'workflow_' id.")
        )

    if not identity.plan_id or not str(identity.plan_id).strip():
        issues.append(_issue("missing_plan_id", "plan_id must be non-empty."))

    if normalize_plan_id(identity.plan_id):
        expected = _canonical_workflow_id(
            identity.plan_id, schema_version=identity.schema_version
        )
        if identity.workflow_id != expected:
            issues.append(
                _issue(
                    "workflow_id_mismatch",
                    f"workflow_id {identity.workflow_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_workflow_history(entry: WorkflowHistory | None) -> ValidationResult:
    """Validate a :class:`WorkflowHistory` entry: id, phase, state."""
    if entry is None:
        return ValidationResult.fail(
            _issue("missing_history", "WorkflowHistory must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not entry.entry_id or not str(entry.entry_id).strip():
        issues.append(_issue("missing_entry_id", "WorkflowHistory.entry_id is required."))

    if not isinstance(entry.phase, WorkflowPhase):
        issues.append(_issue("invalid_phase", f"Unknown phase {entry.phase!r}."))

    if not isinstance(entry.state, WorkflowState):
        issues.append(_issue("invalid_state", f"Unknown state {entry.state!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_workflow_progress(progress: WorkflowProgress | None) -> ValidationResult:
    """Validate a :class:`WorkflowProgress`: bounds and internal consistency."""
    if progress is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if progress.completion_percentage < 0.0 or progress.completion_percentage > 100.0:
        issues.append(
            _issue(
                "completion_out_of_range",
                f"completion_percentage must be in [0, 100], got {progress.completion_percentage}.",
            )
        )

    if progress.completed_steps > progress.total_steps:
        issues.append(
            _issue(
                "completed_exceeds_total",
                "completed_steps must not exceed total_steps.",
            )
        )

    if progress.remaining_steps != progress.total_steps - progress.completed_steps:
        issues.append(
            _issue(
                "remaining_steps_mismatch",
                "remaining_steps must equal total_steps - completed_steps.",
            )
        )

    if progress.completed_objectives > progress.total_objectives:
        issues.append(
            _issue(
                "completed_objectives_exceed_total",
                "completed_objectives must not exceed total_objectives.",
            )
        )

    if progress.total_steps:
        expected_percentage = round(
            progress.completed_steps / progress.total_steps * 100.0, 1
        )
        if progress.completion_percentage != expected_percentage:
            issues.append(
                _issue(
                    "completion_percentage_mismatch",
                    "completion_percentage must match completed/total steps.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_workflow_summary(summary: WorkflowSummary | None) -> ValidationResult:
    """Validate a :class:`WorkflowSummary`: bounds and phase/state validity."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.phase, WorkflowPhase):
        issues.append(_issue("invalid_phase", f"Unknown phase {summary.phase!r}."))

    if not isinstance(summary.state, WorkflowState):
        issues.append(_issue("invalid_state", f"Unknown state {summary.state!r}."))

    if summary.completion_percentage < 0.0 or summary.completion_percentage > 100.0:
        issues.append(
            _issue(
                "completion_out_of_range",
                f"completion_percentage must be in [0, 100], got {summary.completion_percentage}.",
            )
        )

    if summary.execution_state is not None and not isinstance(summary.execution_state, ExecutionState):
        issues.append(
            _issue(
                "invalid_execution_state",
                f"Unknown execution state {summary.execution_state!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _progress_fields_match(stored: WorkflowProgress, computed: WorkflowProgress) -> bool:
    return (
        stored.completion_percentage == computed.completion_percentage
        and stored.completed_steps == computed.completed_steps
        and stored.total_steps == computed.total_steps
        and stored.completed_objectives == computed.completed_objectives
        and stored.total_objectives == computed.total_objectives
        and stored.remaining_steps == computed.remaining_steps
    )


def _summary_fields_match(stored: WorkflowSummary, computed: WorkflowSummary) -> bool:
    return (
        stored.phase == computed.phase
        and stored.state == computed.state
        and stored.completion_percentage == computed.completion_percentage
        and stored.has_execution == computed.has_execution
        and stored.execution_state == computed.execution_state
        and stored.overall_outcome == computed.overall_outcome
    )


def validate_workflow(workflow: Workflow | None) -> ValidationResult:
    """Validate a :class:`Workflow`: identity, plan/execution, phase, history."""
    if workflow is None:
        return ValidationResult.fail(
            _issue("missing_workflow", "Workflow must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not workflow.workflow_id or not workflow.workflow_id.startswith("workflow_"):
        issues.append(
            _issue("invalid_workflow_id", "workflow_id must be a 'workflow_' id.")
        )

    if normalize_plan_id(workflow.plan_id):
        expected = _canonical_workflow_id(
            workflow.plan_id, schema_version=workflow.schema_version
        )
        if workflow.workflow_id != expected:
            issues.append(
                _issue(
                    "workflow_id_mismatch",
                    f"workflow_id {workflow.workflow_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Plan consistency.
    if workflow.plan is None:
        issues.append(_issue("missing_plan", "Workflow.plan must not be null."))
    else:
        if workflow.plan_id != workflow.plan.plan_id:
            issues.append(
                _issue("plan_id_mismatch", "plan_id must match the composed plan.")
            )
        if workflow.investigation_id != workflow.plan.investigation_id:
            issues.append(
                _issue(
                    "investigation_id_mismatch",
                    "investigation_id must match the composed plan.",
                )
            )
        if workflow.investigation_canonical_id != workflow.plan.investigation_canonical_id:
            issues.append(
                _issue(
                    "investigation_canonical_id_mismatch",
                    "investigation_canonical_id must match the composed plan.",
                )
            )

    # Execution consistency.
    if workflow.execution is not None:
        execution = workflow.execution
        if execution.plan_id != workflow.plan_id:
            issues.append(
                _issue(
                    "execution_plan_mismatch",
                    "Execution.plan_id must match the workflow plan.",
                )
            )
        if execution.investigation_id != workflow.investigation_id:
            issues.append(
                _issue(
                    "execution_investigation_mismatch",
                    "Execution.investigation_id must match the workflow.",
                )
            )
        if execution.investigation_canonical_id != workflow.investigation_canonical_id:
            issues.append(
                _issue(
                    "execution_investigation_canonical_mismatch",
                    "Execution.investigation_canonical_id must match the workflow.",
                )
            )

    # Phase/state consistency.
    if not isinstance(workflow.phase, WorkflowPhase):
        issues.append(_issue("invalid_phase", f"Unknown phase {workflow.phase!r}."))
    if not isinstance(workflow.state, WorkflowState):
        issues.append(_issue("invalid_state", f"Unknown state {workflow.state!r}."))
    if isinstance(workflow.state, WorkflowState) and isinstance(workflow.phase, WorkflowPhase):
        expected_phase = STATE_TO_PHASE[workflow.state]
        if workflow.phase != expected_phase:
            issues.append(
                _issue(
                    "phase_state_mismatch",
                    f"State {workflow.state.value} implies phase "
                    f"{expected_phase.value}, not {workflow.phase.value}.",
                )
            )

    # History integrity.
    seen_entry_ids: set[str] = set()
    for i, entry in enumerate(workflow.history):
        entry_result = validate_workflow_history(entry)
        for issue in entry_result.issues:
            issues.append(_issue(issue.code, f"History {i}: {issue.message}"))
        if entry.entry_id in seen_entry_ids:
            issues.append(
                _issue("duplicate_entry_id", f"Duplicate history entry_id {entry.entry_id!r}.")
            )
        seen_entry_ids.add(entry.entry_id)
        expected_entry_id = f"history_{i + 1}"
        if entry.entry_id != expected_entry_id:
            issues.append(
                _issue(
                    "history_entry_id_mismatch",
                    f"History entry {i} must be {expected_entry_id!r}.",
                )
            )

    if workflow.history:
        last = workflow.history[-1]
        if last.phase != workflow.phase or last.state != workflow.state:
            issues.append(
                _issue(
                    "history_out_of_sync",
                    "The latest history entry must reflect the current phase/state.",
                )
            )

    # Progress consistency: stored progress must match the derived progress.
    if workflow.plan is not None:
        computed_progress = compute_progress(workflow.plan, workflow.execution)
        if not _progress_fields_match(workflow.progress, computed_progress):
            issues.append(
                _issue(
                    "progress_consistency",
                    "Workflow.progress must match the derived progress.",
                )
            )
        progress_result = validate_workflow_progress(workflow.progress)
        for issue in progress_result.issues:
            issues.append(issue)

    # Summary consistency: stored summary must match the derived summary.
    if workflow.plan is not None:
        computed_summary = compute_summary(workflow)
        if not _summary_fields_match(workflow.summary, computed_summary):
            issues.append(
                _issue(
                    "summary_consistency",
                    "Workflow.summary must match the derived summary.",
                )
            )
        summary_result = validate_workflow_summary(workflow.summary)
        for issue in summary_result.issues:
            issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
