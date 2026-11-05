"""Orchestration-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no execution, no
scheduling, no agent invocation, no messaging.

Orchestrations consume the Runtime. They coordinate semantically — they never
execute workflows, never invoke agents, never schedule work, and never deliver
messages.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.orchestration.exceptions import (
    OrchestrationCompositionError,
    OrchestrationValidationError,
)
from erie.orchestration.identity import (
    canonical_orchestration_id as _canonical_orchestration_id,
)
from erie.orchestration.identity import (
    is_runtime_id,
    is_session_id,
    is_workflow_id,
)
from erie.orchestration.models import (
    Orchestration,
    OrchestrationIdentity,
    OrchestrationParticipant,
    OrchestrationPolicy,
    OrchestrationStage,
    OrchestrationStageKind,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)
from erie.orchestration.validation import (
    compute_summary,
    validate_orchestration,
    validate_orchestration_identity,
    validate_orchestration_participant,
    validate_orchestration_stage,
    validate_orchestration_summary,
    validate_orchestration_transition,
)

__all__ = [
    "create_orchestration",
    "create_identity",
    "add_participant",
    "add_stage",
    "transition",
    "change_state",
    "derive_summary",
    "validate",
]

TERMINAL_STATES = frozenset(
    {
        OrchestrationState.COMPLETED,
        OrchestrationState.FAILED,
        OrchestrationState.CANCELLED,
    }
)

TERMINAL_STAGE_KINDS = frozenset({OrchestrationStageKind.COMPLETED})

_STATE_TRANSITIONS: dict[OrchestrationState, frozenset[OrchestrationState]] = {
    OrchestrationState.CREATED: frozenset(
        {
            OrchestrationState.PREPARED,
            OrchestrationState.ACTIVE,
            OrchestrationState.CANCELLED,
        }
    ),
    OrchestrationState.PREPARED: frozenset(
        {OrchestrationState.ACTIVE, OrchestrationState.CANCELLED}
    ),
    OrchestrationState.ACTIVE: frozenset(
        {
            OrchestrationState.WAITING,
            OrchestrationState.REVIEWING,
            OrchestrationState.COMPLETED,
            OrchestrationState.FAILED,
            OrchestrationState.CANCELLED,
        }
    ),
    OrchestrationState.WAITING: frozenset(
        {OrchestrationState.ACTIVE, OrchestrationState.REVIEWING, OrchestrationState.CANCELLED}
    ),
    OrchestrationState.REVIEWING: frozenset(
        {
            OrchestrationState.WAITING,
            OrchestrationState.ACTIVE,
            OrchestrationState.COMPLETED,
            OrchestrationState.FAILED,
            OrchestrationState.CANCELLED,
        }
    ),
    OrchestrationState.COMPLETED: frozenset(),
    OrchestrationState.FAILED: frozenset(),
    OrchestrationState.CANCELLED: frozenset(),
}


def create_identity(
    runtime_id: str,
    workflow_id: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic orchestration_id.

    Raises :class:`OrchestrationIdentityError` if the inputs are not stable.
    """
    return _canonical_orchestration_id(
        runtime_id,
        workflow_id,
        schema_version=schema_version,
    )


def _rebuild_orchestration(
    orchestration: Orchestration, **overrides: Any
) -> Orchestration:
    """Return a new Orchestration with selected fields overridden (immutable)."""
    return Orchestration(
        orchestration_id=overrides.get(
            "orchestration_id", orchestration.orchestration_id
        ),
        runtime_id=overrides.get("runtime_id", orchestration.runtime_id),
        workflow_id=overrides.get("workflow_id", orchestration.workflow_id),
        session_id=overrides.get("session_id", orchestration.session_id),
        participants=overrides.get("participants", orchestration.participants),
        stages=overrides.get("stages", orchestration.stages),
        current_stage=overrides.get("current_stage", orchestration.current_stage),
        transitions=overrides.get("transitions", orchestration.transitions),
        state=overrides.get("state", orchestration.state),
        policy=overrides.get("policy", orchestration.policy),
        summary=overrides.get("summary", orchestration.summary),
        metadata=deepcopy(overrides.get("metadata", orchestration.metadata)),
        schema_version=overrides.get("schema_version", orchestration.schema_version),
    )


def _finalize(orchestration: Orchestration) -> Orchestration:
    """Rebuild an orchestration with its derived summary and validate it."""
    rebuilt = _rebuild_orchestration(
        orchestration,
        summary=compute_summary(orchestration),
    )

    result = validate_orchestration(rebuilt)
    if not result.valid:
        raise OrchestrationValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return rebuilt


def _require_live(orchestration: Orchestration) -> None:
    """Reject operations on an orchestration in a terminal state."""
    if orchestration.state in TERMINAL_STATES:
        raise OrchestrationCompositionError(
            f"Cannot modify an orchestration in terminal state {orchestration.state.value!r}."
        )


def create_orchestration(
    runtime_id: str,
    workflow_id: str,
    *,
    session_id: str | None = None,
    policy: OrchestrationPolicy = OrchestrationPolicy.SERIAL,
    state: OrchestrationState = OrchestrationState.CREATED,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Orchestration:
    """Create a deterministic :class:`Orchestration`.

    An orchestration coordinates one runtime flow; it never executes it.
    """
    if not is_runtime_id(runtime_id):
        raise OrchestrationCompositionError(
            "An orchestration requires a 'runtime_' id."
        )
    if not is_workflow_id(workflow_id):
        raise OrchestrationCompositionError(
            "An orchestration requires a 'workflow_' id."
        )
    if session_id is not None and not is_session_id(session_id):
        raise OrchestrationCompositionError(
            "A session reference must be a 'session_' id."
        )
    if not isinstance(policy, OrchestrationPolicy):
        raise OrchestrationCompositionError(f"Invalid policy {policy!r}.")
    if not isinstance(state, OrchestrationState):
        raise OrchestrationCompositionError(f"Invalid state {state!r}.")

    orchestration_id = _canonical_orchestration_id(
        runtime_id,
        workflow_id,
        schema_version=schema_version,
    )

    orchestration = Orchestration(
        orchestration_id=orchestration_id,
        runtime_id=runtime_id,
        workflow_id=workflow_id,
        session_id=session_id,
        participants=(),
        stages=(),
        current_stage="",
        transitions=(),
        state=state,
        policy=policy,
        summary=OrchestrationSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(orchestration)


def add_participant(
    orchestration: Orchestration,
    participant: OrchestrationParticipant,
) -> Orchestration:
    """Return a new :class:`Orchestration` with a participant added.

    If a participant with the same ``participant_id`` exists, the existing one
    is replaced. Participants never execute work.
    """
    if orchestration is None:
        raise OrchestrationCompositionError(
            "Cannot add a participant to a None orchestration."
        )
    if participant is None:
        raise OrchestrationCompositionError("Cannot add a None participant.")
    _require_live(orchestration)

    participant_result = validate_orchestration_participant(participant)
    if not participant_result.valid:
        raise OrchestrationCompositionError(
            "; ".join(i.message for i in participant_result.issues)
        )

    new_participants: list[OrchestrationParticipant] = []
    seen = False
    for existing in orchestration.participants:
        if existing.participant_id == participant.participant_id:
            new_participants.append(participant)
            seen = True
        else:
            new_participants.append(existing)
    if not seen:
        new_participants.append(participant)

    return _finalize(
        _rebuild_orchestration(
            orchestration, participants=tuple(new_participants)
        )
    )


def add_stage(
    orchestration: Orchestration,
    stage: OrchestrationStage,
) -> Orchestration:
    """Return a new :class:`Orchestration` with a stage appended.

    The appended stage becomes the current stage. Stages describe
    orchestration — they never perform execution.
    """
    if orchestration is None:
        raise OrchestrationCompositionError("Cannot add a stage to None.")
    if stage is None:
        raise OrchestrationCompositionError("Cannot add a None stage.")
    _require_live(orchestration)

    stage_result = validate_orchestration_stage(stage)
    if not stage_result.valid:
        raise OrchestrationCompositionError(
            "; ".join(i.message for i in stage_result.issues)
        )

    if any(existing.stage_id == stage.stage_id for existing in orchestration.stages):
        raise OrchestrationCompositionError(
            f"Duplicate stage_id {stage.stage_id!r}."
        )

    new_stages = orchestration.stages + (stage,)
    return _finalize(
        _rebuild_orchestration(
            orchestration,
            stages=new_stages,
            current_stage=stage.stage_id,
        )
    )


def transition(
    orchestration: Orchestration,
    source_stage_id: str,
    destination_stage_id: str,
    rationale: str = "",
) -> Orchestration:
    """Return a new :class:`Orchestration` moved between stages.

    The source must be the current stage and its kind must not be terminal.
    The destination must resolve to an existing stage.
    """
    if orchestration is None:
        raise OrchestrationCompositionError("Cannot transition a None orchestration.")
    _require_live(orchestration)

    if not orchestration.current_stage:
        raise OrchestrationCompositionError(
            "Cannot transition an orchestration without a current stage."
        )
    if source_stage_id != orchestration.current_stage:
        raise OrchestrationCompositionError(
            f"Transition source {source_stage_id!r} must be the current stage "
            f"{orchestration.current_stage!r}."
        )

    stage_ids = {stage.stage_id for stage in orchestration.stages}
    if source_stage_id not in stage_ids:
        raise OrchestrationCompositionError(
            f"Transition source {source_stage_id!r} does not resolve to a stage."
        )
    if destination_stage_id not in stage_ids:
        raise OrchestrationCompositionError(
            f"Transition destination {destination_stage_id!r} does not resolve to a stage."
        )
    if source_stage_id == destination_stage_id:
        raise OrchestrationCompositionError(
            "A transition must not move a stage onto itself."
        )

    source_stage = next(
        stage for stage in orchestration.stages if stage.stage_id == source_stage_id
    )
    if source_stage.kind in TERMINAL_STAGE_KINDS:
        raise OrchestrationCompositionError(
            f"Cannot leave terminal stage {source_stage_id!r}."
        )

    transition_id = f"transition_{len(orchestration.transitions) + 1}"
    new_transition = OrchestrationTransition(
        transition_id=transition_id,
        source_stage=source_stage_id,
        destination_stage=destination_stage_id,
        rationale=str(rationale).strip(),
    )

    return _finalize(
        _rebuild_orchestration(
            orchestration,
            transitions=orchestration.transitions + (new_transition,),
            current_stage=destination_stage_id,
        )
    )


def change_state(
    orchestration: Orchestration,
    new_state: OrchestrationState,
) -> Orchestration:
    """Return a new :class:`Orchestration` in ``new_state``.

    Terminal states are never regressed.
    """
    if orchestration is None:
        raise OrchestrationCompositionError("Cannot change state on None.")
    if not isinstance(new_state, OrchestrationState):
        raise OrchestrationCompositionError(f"Invalid state {new_state!r}.")
    if orchestration.state in TERMINAL_STATES:
        raise OrchestrationCompositionError(
            f"Cannot change state from terminal state {orchestration.state.value!r}."
        )
    allowed = _STATE_TRANSITIONS.get(orchestration.state, frozenset())
    if new_state not in allowed:
        raise OrchestrationCompositionError(
            f"Cannot transition from {orchestration.state.value!r} to {new_state.value!r}."
        )
    return _finalize(_rebuild_orchestration(orchestration, state=new_state))


def derive_summary(orchestration: Orchestration) -> OrchestrationSummary:
    """Derive the immutable :class:`OrchestrationSummary`.

    Summary is derived only.
    """
    if orchestration is None:
        raise OrchestrationCompositionError("Cannot derive a summary for None.")
    return compute_summary(orchestration)


def validate(
    obj: (
        Orchestration
        | OrchestrationParticipant
        | OrchestrationStage
        | OrchestrationTransition
        | OrchestrationSummary
        | OrchestrationIdentity
        | None
    ),
) -> Any:
    """Validate an orchestration object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.orchestration.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Orchestration):
        return validate_orchestration(obj)
    if isinstance(obj, OrchestrationParticipant):
        return validate_orchestration_participant(obj)
    if isinstance(obj, OrchestrationStage):
        return validate_orchestration_stage(obj)
    if isinstance(obj, OrchestrationTransition):
        return validate_orchestration_transition(obj)
    if isinstance(obj, OrchestrationSummary):
        return validate_orchestration_summary(obj)
    if isinstance(obj, OrchestrationIdentity):
        return validate_orchestration_identity(obj)
    return ValidationResult.ok()
