"""Workflow-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no queues, no schedulers,
no workers, no agents.

Workflow composes Planning and Execution into a deterministic lifecycle. It
never performs work, never schedules work, and never invokes agents. The engine
never generates timestamps — all history markers are caller-supplied.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.execution.models import Execution, ExecutionState
from erie.planning.models import Plan
from erie.workflow.exceptions import (
    WorkflowCompositionError,
    WorkflowIdentityError,
    WorkflowStateError,
    WorkflowValidationError,
)
from erie.workflow.identity import (
    canonical_workflow_id as _canonical_workflow_id,
)
from erie.workflow.identity import workflow_identity
from erie.workflow.models import (
    Workflow,
    WorkflowHistory,
    WorkflowIdentity,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)
from erie.workflow.validation import (
    compute_progress,
    compute_summary,
    validate_phase_transition,
    validate_workflow,
    validate_workflow_history,
    validate_workflow_identity,
    validate_workflow_progress,
    validate_workflow_summary,
)

__all__ = [
    "create_workflow",
    "create_identity",
    "attach_execution",
    "advance_phase",
    "reflect_execution",
    "derive_progress",
    "derive_summary",
    "validate",
]

_STATE_FOR_PHASE: dict[WorkflowPhase, WorkflowState] = {
    WorkflowPhase.PLANNED: WorkflowState.PLAN_READY,
    WorkflowPhase.READY: WorkflowState.READY_TO_EXECUTE,
    WorkflowPhase.EXECUTING: WorkflowState.EXECUTION_RUNNING,
    WorkflowPhase.PAUSED: WorkflowState.PAUSED,
    WorkflowPhase.COMPLETED: WorkflowState.COMPLETED,
    WorkflowPhase.FAILED: WorkflowState.FAILED,
    WorkflowPhase.CANCELLED: WorkflowState.CANCELLED,
}

_EXECUTION_TO_PHASE_STATE: dict[ExecutionState, tuple[WorkflowPhase, WorkflowState]] = {
    ExecutionState.PENDING: (WorkflowPhase.READY, WorkflowState.READY_TO_EXECUTE),
    ExecutionState.READY: (WorkflowPhase.READY, WorkflowState.READY_TO_EXECUTE),
    ExecutionState.RUNNING: (WorkflowPhase.EXECUTING, WorkflowState.EXECUTION_RUNNING),
    ExecutionState.BLOCKED: (WorkflowPhase.EXECUTING, WorkflowState.EXECUTION_BLOCKED),
    ExecutionState.PAUSED: (WorkflowPhase.PAUSED, WorkflowState.PAUSED),
    ExecutionState.COMPLETED: (WorkflowPhase.COMPLETED, WorkflowState.COMPLETED),
    ExecutionState.FAILED: (WorkflowPhase.FAILED, WorkflowState.FAILED),
    ExecutionState.CANCELLED: (WorkflowPhase.CANCELLED, WorkflowState.CANCELLED),
}

_TERMINAL_PHASES = frozenset(
    {WorkflowPhase.COMPLETED, WorkflowPhase.FAILED, WorkflowPhase.CANCELLED}
)


def create_identity(
    plan: Plan,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic workflow_id for a plan.

    Raises :class:`WorkflowIdentityError` if the plan id is missing.
    """
    if not plan.plan_id or not str(plan.plan_id).strip():
        raise WorkflowIdentityError("Plan id is required for workflow identity.")
    return _canonical_workflow_id(plan.plan_id, schema_version=schema_version)


def _rebuild_workflow(workflow: Workflow, **overrides: Any) -> Workflow:
    """Return a new Workflow with selected fields overridden (immutable)."""
    return Workflow(
        workflow_id=overrides.get("workflow_id", workflow.workflow_id),
        plan_id=overrides.get("plan_id", workflow.plan_id),
        investigation_id=overrides.get("investigation_id", workflow.investigation_id),
        investigation_canonical_id=overrides.get(
            "investigation_canonical_id", workflow.investigation_canonical_id
        ),
        plan=overrides.get("plan", workflow.plan),
        execution=overrides.get("execution", workflow.execution),
        phase=overrides.get("phase", workflow.phase),
        state=overrides.get("state", workflow.state),
        history=overrides.get("history", workflow.history),
        progress=overrides.get("progress", workflow.progress),
        summary=overrides.get("summary", workflow.summary),
        metadata=deepcopy(overrides.get("metadata", workflow.metadata)),
        schema_version=overrides.get("schema_version", workflow.schema_version),
    )


def _append_history(
    workflow: Workflow,
    phase: WorkflowPhase,
    state: WorkflowState,
    description: str,
    marker: str | None,
) -> tuple[WorkflowHistory, ...]:
    entry = WorkflowHistory(
        entry_id=f"history_{len(workflow.history) + 1}",
        phase=phase,
        state=state,
        description=description,
        marker=marker,
    )
    return workflow.history + (entry,)


def _finalize(workflow: Workflow) -> Workflow:
    """Rebuild a workflow with derived progress and summary."""
    rebuilt = _rebuild_workflow(
        workflow,
        progress=compute_progress(workflow.plan, workflow.execution),
        summary=compute_summary(workflow),
    )

    result = validate_workflow(rebuilt)
    if not result.valid:
        raise WorkflowValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_workflow(
    plan: Plan,
    *,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Workflow:
    """Create a deterministic :class:`Workflow` from a plan.

    The workflow starts in phase ``planned``, state ``created``, with no
    execution attached. The plan is never mutated.
    """
    if plan is None:
        raise WorkflowCompositionError("Cannot create a workflow for a None plan.")

    identity = workflow_identity(plan, schema_version=schema_version)

    initial_history = (
        WorkflowHistory(
            entry_id="history_1",
            phase=WorkflowPhase.PLANNED,
            state=WorkflowState.CREATED,
            description="Workflow created.",
        ),
    )

    workflow = Workflow(
        workflow_id=identity.workflow_id,
        plan_id=identity.plan_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        plan=plan,
        execution=None,
        phase=WorkflowPhase.PLANNED,
        state=WorkflowState.CREATED,
        history=initial_history,
        progress=WorkflowProgress(),
        summary=WorkflowSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(workflow)


def attach_execution(
    workflow: Workflow,
    execution: Execution,
    *,
    marker: str | None = None,
    description: str | None = None,
) -> Workflow:
    """Return a new :class:`Workflow` with an execution attached (immutable).

    The execution must reference the workflow's plan. The workflow transitions
    to phase ``ready``, state ``ready_to_execute``.
    """
    if workflow is None:
        raise WorkflowCompositionError("Cannot attach an execution to a None workflow.")
    if execution is None:
        raise WorkflowCompositionError("Cannot attach a None execution.")

    if execution.plan_id != workflow.plan_id:
        raise WorkflowCompositionError(
            "Execution must reference the workflow's plan."
        )

    if workflow.phase not in (WorkflowPhase.PLANNED, WorkflowPhase.READY):
        raise WorkflowStateError(
            f"Execution can only be attached during phases planned/ready, "
            f"not {workflow.phase.value}."
        )

    new_phase = WorkflowPhase.READY
    new_state = WorkflowState.READY_TO_EXECUTE
    history = _append_history(
        workflow,
        new_phase,
        new_state,
        description or "Execution attached.",
        marker,
    )

    rebuilt = _rebuild_workflow(
        workflow,
        execution=execution,
        phase=new_phase,
        state=new_state,
        history=history,
    )
    return _finalize(rebuilt)


def advance_phase(
    workflow: Workflow,
    phase: WorkflowPhase,
    *,
    marker: str | None = None,
    description: str | None = None,
) -> Workflow:
    """Return a new :class:`Workflow` advanced to ``phase`` (immutable).

    Transitions are validated; terminal phases are never regressed. Advancing
    to ``ready`` or ``executing`` requires an attached execution.
    """
    if workflow is None:
        raise WorkflowCompositionError("Cannot advance a None workflow.")

    transition = validate_phase_transition(workflow.phase, phase)
    if not transition.valid:
        raise WorkflowStateError("; ".join(i.message for i in transition.issues))

    if phase in (WorkflowPhase.READY, WorkflowPhase.EXECUTING) and workflow.execution is None:
        raise WorkflowStateError(
            f"Phase {phase.value} requires an execution to be attached."
        )

    new_state = _STATE_FOR_PHASE[phase]
    history = _append_history(
        workflow,
        phase,
        new_state,
        description or f"Phase advanced to {phase.value}.",
        marker,
    )

    rebuilt = _rebuild_workflow(
        workflow,
        phase=phase,
        state=new_state,
        history=history,
    )
    return _finalize(rebuilt)


def reflect_execution(
    workflow: Workflow,
    *,
    marker: str | None = None,
    description: str | None = None,
) -> Workflow:
    """Return a new :class:`Workflow` whose phase/state reflect its execution.

    The phase and state are derived from the execution's current state. A
    terminal workflow phase is never regressed. If nothing changed, the
    workflow is returned unchanged.
    """
    if workflow is None:
        raise WorkflowCompositionError("Cannot reflect execution on a None workflow.")

    if workflow.execution is None:
        return workflow

    derived_phase, derived_state = _EXECUTION_TO_PHASE_STATE[workflow.execution.state]

    if workflow.phase in _TERMINAL_PHASES and derived_phase != workflow.phase:
        return workflow

    if derived_phase == workflow.phase and derived_state == workflow.state:
        return workflow

    history = _append_history(
        workflow,
        derived_phase,
        derived_state,
        description or f"Execution state: {workflow.execution.state.value}.",
        marker,
    )

    rebuilt = _rebuild_workflow(
        workflow,
        phase=derived_phase,
        state=derived_state,
        history=history,
    )
    return _finalize(rebuilt)


def derive_progress(workflow: Workflow) -> WorkflowProgress:
    """Derive the :class:`WorkflowProgress` for a workflow.

    Progress is derived only — from the plan and its execution.
    """
    if workflow is None:
        raise WorkflowCompositionError("Cannot derive progress for None.")
    return compute_progress(workflow.plan, workflow.execution)


def derive_summary(workflow: Workflow) -> WorkflowSummary:
    """Derive the immutable :class:`WorkflowSummary` for a workflow.

    Summary is derived only.
    """
    if workflow is None:
        raise WorkflowCompositionError("Cannot derive a summary for None.")
    return compute_summary(workflow)


def validate(
    obj: (
        Workflow
        | WorkflowHistory
        | WorkflowProgress
        | WorkflowSummary
        | WorkflowIdentity
        | None
    ),
) -> Any:
    """Validate a workflow object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.workflow.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Workflow):
        return validate_workflow(obj)
    if isinstance(obj, WorkflowHistory):
        return validate_workflow_history(obj)
    if isinstance(obj, WorkflowProgress):
        return validate_workflow_progress(obj)
    if isinstance(obj, WorkflowSummary):
        return validate_workflow_summary(obj)
    if isinstance(obj, WorkflowIdentity):
        return validate_workflow_identity(obj)
    return ValidationResult.ok()
