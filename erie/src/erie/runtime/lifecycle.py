"""Runtime-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no agents, no scheduling,
no orchestration, no workflow execution.

The Runtime composes the frozen ERIE Engine v1.0. It never changes engine
meaning and never performs work itself.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.runtime.exceptions import (
    RuntimeCompositionError,
    RuntimeStateError,
    RuntimeValidationError,
)
from erie.runtime.identity import (
    canonical_runtime_id as _canonical_runtime_id,
)
from erie.runtime.identity import runtime_identity
from erie.runtime.models import (
    Runtime,
    RuntimeContext,
    RuntimeExecution,
    RuntimeIdentity,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)
from erie.runtime.validation import (
    compute_summary,
    validate_runtime,
    validate_runtime_context,
    validate_runtime_identity,
    validate_runtime_summary,
    validate_state_transition,
)

__all__ = [
    "create_runtime",
    "create_identity",
    "attach_session",
    "attach_context",
    "attach_workflow",
    "attach_strategy",
    "attach_objective",
    "create_execution",
    "change_state",
    "create_snapshot",
    "derive_summary",
    "validate",
]


def create_identity(
    session_id: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic runtime_id for a session.

    Raises :class:`RuntimeIdentityError` if the session id is missing.
    """
    return _canonical_runtime_id(session_id, schema_version=schema_version)


def _rebuild_runtime(runtime: Runtime, **overrides: Any) -> Runtime:
    """Return a new Runtime with selected fields overridden (immutable)."""
    return Runtime(
        runtime_id=overrides.get("runtime_id", runtime.runtime_id),
        session_id=overrides.get("session_id", runtime.session_id),
        state=overrides.get("state", runtime.state),
        context=overrides.get("context", runtime.context),
        executions=overrides.get("executions", runtime.executions),
        snapshots=overrides.get("snapshots", runtime.snapshots),
        summary=overrides.get("summary", runtime.summary),
        metadata=deepcopy(overrides.get("metadata", runtime.metadata)),
        schema_version=overrides.get("schema_version", runtime.schema_version),
    )


def _finalize(runtime: Runtime) -> Runtime:
    """Rebuild a runtime with its derived summary and validate it."""
    rebuilt = _rebuild_runtime(runtime, summary=compute_summary(runtime))

    result = validate_runtime(rebuilt)
    if not result.valid:
        raise RuntimeValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_runtime(
    session_id: str,
    *,
    context: RuntimeContext | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Runtime:
    """Create a deterministic :class:`Runtime` for a session.

    The runtime starts in state ``initializing``.
    """
    if not session_id or not str(session_id).strip():
        raise RuntimeCompositionError("A session id is required.")

    identity = runtime_identity(session_id, schema_version=schema_version)

    runtime_context = context if context is not None else RuntimeContext(
        context_id="runtime_context"
    )

    context_result = validate_runtime_context(runtime_context)
    if not context_result.valid:
        raise RuntimeCompositionError(
            "; ".join(i.message for i in context_result.issues)
        )

    runtime = Runtime(
        runtime_id=identity.runtime_id,
        session_id=identity.session_id,
        state=RuntimeState.INITIALIZING,
        context=runtime_context,
        executions=(),
        snapshots=(),
        summary=RuntimeSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(runtime)


def _rebuild_context(runtime: Runtime, **overrides: Any) -> RuntimeContext:
    current = runtime.context
    return RuntimeContext(
        context_id=overrides.get("context_id", current.context_id),
        session_reference=overrides.get(
            "session_reference", current.session_reference
        ),
        context_reference=overrides.get(
            "context_reference", current.context_reference
        ),
        workflow_ids=overrides.get("workflow_ids", current.workflow_ids),
        strategy_id=overrides.get("strategy_id", current.strategy_id),
        objective_ids=overrides.get("objective_ids", current.objective_ids),
        metadata=deepcopy(overrides.get("metadata", current.metadata)),
    )


def attach_session(runtime: Runtime, session_reference: str) -> Runtime:
    """Return a new :class:`Runtime` with its session reference set."""
    if runtime is None:
        raise RuntimeCompositionError("Cannot attach to a None runtime.")
    if not session_reference or not str(session_reference).strip():
        raise RuntimeCompositionError("A session reference is required.")

    context = _rebuild_context(runtime, session_reference=session_reference)
    return _finalize(_rebuild_runtime(runtime, context=context))


def attach_context(runtime: Runtime, context_reference: str) -> Runtime:
    """Return a new :class:`Runtime` with its context reference set."""
    if runtime is None:
        raise RuntimeCompositionError("Cannot attach to a None runtime.")
    if not context_reference or not str(context_reference).strip():
        raise RuntimeCompositionError("A context reference is required.")

    context = _rebuild_context(runtime, context_reference=context_reference)
    return _finalize(_rebuild_runtime(runtime, context=context))


def attach_workflow(runtime: Runtime, workflow_id: str) -> Runtime:
    """Return a new :class:`Runtime` with a workflow referenced (immutable).

    The same workflow id is never duplicated in the context.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot attach to a None runtime.")
    if not workflow_id or not str(workflow_id).strip():
        raise RuntimeCompositionError("A workflow id is required.")

    workflow_ids = runtime.context.workflow_ids
    if workflow_id in workflow_ids:
        return runtime
    context = _rebuild_context(runtime, workflow_ids=workflow_ids + (workflow_id,))
    return _finalize(_rebuild_runtime(runtime, context=context))


def attach_strategy(runtime: Runtime, strategy_id: str) -> Runtime:
    """Return a new :class:`Runtime` with its strategy reference set.

    A runtime holds at most one strategy; attaching a new one replaces it.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot attach to a None runtime.")
    if not strategy_id or not str(strategy_id).strip():
        raise RuntimeCompositionError("A strategy id is required.")

    context = _rebuild_context(runtime, strategy_id=strategy_id)
    return _finalize(_rebuild_runtime(runtime, context=context))


def attach_objective(runtime: Runtime, objective_id: str) -> Runtime:
    """Return a new :class:`Runtime` with an objective referenced (immutable).

    The same objective id is never duplicated in the context.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot attach to a None runtime.")
    if not objective_id or not str(objective_id).strip():
        raise RuntimeCompositionError("An objective id is required.")

    objective_ids = runtime.context.objective_ids
    if objective_id in objective_ids:
        return runtime
    context = _rebuild_context(runtime, objective_ids=objective_ids + (objective_id,))
    return _finalize(_rebuild_runtime(runtime, context=context))


def create_execution(
    runtime: Runtime,
    *,
    workflow_id: str = "",
    objective_id: str | None = None,
    strategy_id: str | None = None,
    decision_id: str | None = None,
) -> Runtime:
    """Return a new :class:`Runtime` with an execution cycle recorded.

    Execution ids are deterministic (``execution_N``). No scheduling and no
    orchestration.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot create an execution on None.")
    if workflow_id and workflow_id not in runtime.context.workflow_ids:
        raise RuntimeCompositionError(
            "The execution's workflow must be referenced by the runtime context."
        )

    execution = RuntimeExecution(
        execution_id=f"execution_{len(runtime.executions) + 1}",
        workflow_id=workflow_id,
        objective_id=objective_id,
        strategy_id=strategy_id,
        decision_id=decision_id,
    )

    return _finalize(
        _rebuild_runtime(runtime, executions=runtime.executions + (execution,))
    )


def change_state(runtime: Runtime, state: RuntimeState) -> Runtime:
    """Return a new :class:`Runtime` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot change state on None.")

    transition = validate_state_transition(runtime.state, state)
    if not transition.valid:
        raise RuntimeStateError("; ".join(i.message for i in transition.issues))

    return _finalize(_rebuild_runtime(runtime, state=state))


def create_snapshot(runtime: Runtime) -> Runtime:
    """Return a new :class:`Runtime` with an immutable snapshot captured.

    Snapshot ids are deterministic (``snapshot_N``). Snapshots contain
    references only — no serialization logic.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot snapshot a None runtime.")

    snapshot = RuntimeSnapshot(
        snapshot_id=f"snapshot_{len(runtime.snapshots) + 1}",
        state=runtime.state,
        context=runtime.context,
        execution=runtime.executions[-1] if runtime.executions else None,
    )

    return _finalize(
        _rebuild_runtime(runtime, snapshots=runtime.snapshots + (snapshot,))
    )


def derive_summary(runtime: Runtime) -> RuntimeSummary:
    """Derive the immutable :class:`RuntimeSummary` for a runtime.

    Summary is derived only.
    """
    if runtime is None:
        raise RuntimeCompositionError("Cannot derive a summary for None.")
    return compute_summary(runtime)


def validate(
    obj: (
        Runtime
        | RuntimeContext
        | RuntimeExecution
        | RuntimeSnapshot
        | RuntimeSummary
        | RuntimeIdentity
        | None
    ),
) -> Any:
    """Validate a runtime object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.runtime.validation import (
        ValidationIssue,
        ValidationResult,
        validate_runtime_execution,
        validate_runtime_snapshot,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Runtime):
        return validate_runtime(obj)
    if isinstance(obj, RuntimeContext):
        return validate_runtime_context(obj)
    if isinstance(obj, RuntimeExecution):
        return validate_runtime_execution(obj)
    if isinstance(obj, RuntimeSnapshot):
        return validate_runtime_snapshot(obj)
    if isinstance(obj, RuntimeSummary):
        return validate_runtime_summary(obj)
    if isinstance(obj, RuntimeIdentity):
        return validate_runtime_identity(obj)
    return ValidationResult.ok()
