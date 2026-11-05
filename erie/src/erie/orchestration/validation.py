"""Orchestration-domain validation.

Runtime invariants only. No infrastructure validation, no execution or
scheduling checks. Validation recomputes deterministic identity and checks
structural invariants: valid runtime/workflow/session references, unique
participants, stage integrity, transition integrity, policy consistency, state
validity, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.orchestration.identity import (
    canonical_orchestration_id as _canonical_orchestration_id,
)
from erie.orchestration.identity import (
    is_runtime_id,
    is_session_id,
    is_workflow_id,
    normalize_runtime_id,
)
from erie.orchestration.models import (
    Orchestration,
    OrchestrationIdentity,
    OrchestrationParticipant,
    OrchestrationParticipantState,
    OrchestrationPolicy,
    OrchestrationResponsibilityKind,
    OrchestrationStage,
    OrchestrationStageKind,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_orchestration",
    "validate_orchestration_identity",
    "validate_orchestration_participant",
    "validate_orchestration_stage",
    "validate_orchestration_transition",
    "validate_orchestration_policy",
    "validate_orchestration_state",
    "validate_orchestration_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an orchestration object."""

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


def compute_summary(orchestration: Orchestration) -> OrchestrationSummary:
    """Derive the orchestration summary deterministically."""
    return OrchestrationSummary(
        orchestration_id=orchestration.orchestration_id,
        participant_count=len(orchestration.participants),
        stage_count=len(orchestration.stages),
        current_stage=orchestration.current_stage,
        current_state=orchestration.state,
        transition_count=len(orchestration.transitions),
        policy=orchestration.policy,
    )


def validate_orchestration_identity(
    identity: OrchestrationIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of an :class:`OrchestrationIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "OrchestrationIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.orchestration_id or not identity.orchestration_id.startswith(
        "orchestration_"
    ):
        issues.append(
            _issue(
                "invalid_orchestration_id",
                "orchestration_id must be an 'orchestration_' id.",
            )
        )

    if not is_runtime_id(identity.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if not is_workflow_id(identity.workflow_id):
        issues.append(
            _issue(
                "invalid_workflow",
                "workflow_id must be a 'workflow_' id.",
            )
        )

    if normalize_runtime_id(identity.runtime_id) and str(identity.workflow_id).strip():
        expected = _canonical_orchestration_id(
            identity.runtime_id,
            identity.workflow_id,
            schema_version=identity.schema_version,
        )
        if identity.orchestration_id != expected:
            issues.append(
                _issue(
                    "orchestration_id_mismatch",
                    f"orchestration_id {identity.orchestration_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_orchestration_participant(
    participant: OrchestrationParticipant | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationParticipant`."""
    if participant is None:
        return ValidationResult.fail(
            _issue("missing_participant", "OrchestrationParticipant must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not (
        participant.participant_id.startswith("agent_")
        or participant.participant_id.startswith("specialist_")
    ):
        issues.append(
            _issue(
                "invalid_participant",
                "participant_id must reference an Agent or Specialist.",
            )
        )

    if not participant.role or not str(participant.role).strip():
        issues.append(_issue("missing_role", "role must be non-empty."))

    if not isinstance(participant.participation_state, OrchestrationParticipantState):
        issues.append(
            _issue(
                "invalid_participation_state",
                f"Unknown participation state {participant.participation_state!r}.",
            )
        )

    responsibility_ids: set[str] = set()
    for i, responsibility in enumerate(participant.responsibilities):
        if (
            not responsibility.responsibility_id
            or not str(responsibility.responsibility_id).strip()
        ):
            issues.append(
                _issue(
                    "missing_responsibility_id",
                    f"Responsibility {i}: responsibility_id is required.",
                )
            )
        if not isinstance(responsibility.kind, OrchestrationResponsibilityKind):
            issues.append(
                _issue(
                    "invalid_responsibility_kind",
                    f"Responsibility {i}: unknown kind {responsibility.kind!r}.",
                )
            )
        if not responsibility.reference or not str(responsibility.reference).strip():
            issues.append(
                _issue(
                    "missing_responsibility_reference",
                    f"Responsibility {i}: reference is required.",
                )
            )
        if responsibility.responsibility_id in responsibility_ids:
            issues.append(
                _issue(
                    "duplicate_responsibility_id",
                    f"Duplicate responsibility_id {responsibility.responsibility_id!r}.",
                )
            )
        responsibility_ids.add(responsibility.responsibility_id)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_orchestration_stage(
    stage: OrchestrationStage | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationStage`: id and kind."""
    if stage is None:
        return ValidationResult.fail(
            _issue("missing_stage", "OrchestrationStage must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not stage.stage_id or not str(stage.stage_id).strip():
        issues.append(
            _issue("missing_stage_id", "OrchestrationStage.stage_id is required.")
        )

    if not isinstance(stage.kind, OrchestrationStageKind):
        issues.append(
            _issue("invalid_stage_kind", f"Unknown stage kind {stage.kind!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_orchestration_transition(
    transition: OrchestrationTransition | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationTransition`: source, destination."""
    if transition is None:
        return ValidationResult.fail(
            _issue("missing_transition", "OrchestrationTransition must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not transition.transition_id or not str(transition.transition_id).strip():
        issues.append(
            _issue(
                "missing_transition_id",
                "OrchestrationTransition.transition_id is required.",
            )
        )

    if not transition.source_stage or not str(transition.source_stage).strip():
        issues.append(
            _issue(
                "missing_source_stage",
                "OrchestrationTransition.source_stage is required.",
            )
        )

    if not transition.destination_stage or not str(
        transition.destination_stage
    ).strip():
        issues.append(
            _issue(
                "missing_destination_stage",
                "OrchestrationTransition.destination_stage is required.",
            )
        )

    if (
        transition.source_stage
        and transition.destination_stage
        and transition.source_stage == transition.destination_stage
    ):
        issues.append(
            _issue(
                "self_transition",
                "A transition must not move a stage onto itself.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_orchestration_policy(
    policy: OrchestrationPolicy | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationPolicy` value."""
    if policy is None:
        return ValidationResult.fail(
            _issue("missing_policy", "OrchestrationPolicy must not be null.")
        )
    if not isinstance(policy, OrchestrationPolicy):
        return ValidationResult.fail(
            _issue("invalid_policy", f"Unknown policy {policy!r}.")
        )
    return ValidationResult.ok()


def validate_orchestration_state(
    state: OrchestrationState | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationState` value."""
    if state is None:
        return ValidationResult.fail(
            _issue("missing_state", "OrchestrationState must not be null.")
        )
    if not isinstance(state, OrchestrationState):
        return ValidationResult.fail(
            _issue("invalid_state", f"Unknown state {state!r}.")
        )
    return ValidationResult.ok()


def validate_orchestration_summary(
    summary: OrchestrationSummary | None,
) -> ValidationResult:
    """Validate an :class:`OrchestrationSummary`: enums and derived counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.current_state, OrchestrationState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    if not isinstance(summary.policy, OrchestrationPolicy):
        issues.append(
            _issue("invalid_policy", f"Unknown policy {summary.policy!r}.")
        )

    for name in ("participant_count", "stage_count", "transition_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue(
                    "negative_count",
                    f"OrchestrationSummary.{name} must be non-negative.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(
    stored: OrchestrationSummary, computed: OrchestrationSummary
) -> bool:
    return (
        stored.orchestration_id == computed.orchestration_id
        and stored.participant_count == computed.participant_count
        and stored.stage_count == computed.stage_count
        and stored.current_stage == computed.current_stage
        and stored.current_state == computed.current_state
        and stored.transition_count == computed.transition_count
        and stored.policy == computed.policy
    )


def validate_orchestration(
    orchestration: Orchestration | None,
) -> ValidationResult:
    """Validate an :class:`Orchestration`: identity, references, participants,
    stages, transitions, policy, state, and summary."""
    if orchestration is None:
        return ValidationResult.fail(
            _issue("missing_orchestration", "Orchestration must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not orchestration.orchestration_id or not orchestration.orchestration_id.startswith(
        "orchestration_"
    ):
        issues.append(
            _issue(
                "invalid_orchestration_id",
                "orchestration_id must be an 'orchestration_' id.",
            )
        )

    if not is_runtime_id(orchestration.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if not is_workflow_id(orchestration.workflow_id):
        issues.append(
            _issue(
                "invalid_workflow",
                "workflow_id must be a 'workflow_' id.",
            )
        )

    if orchestration.session_id is not None and not is_session_id(
        orchestration.session_id
    ):
        issues.append(
            _issue(
                "invalid_session",
                "session_id must be a 'session_' id.",
            )
        )

    if normalize_runtime_id(orchestration.runtime_id):
        expected = _canonical_orchestration_id(
            orchestration.runtime_id,
            orchestration.workflow_id,
            schema_version=orchestration.schema_version,
        )
        if orchestration.orchestration_id != expected:
            issues.append(
                _issue(
                    "orchestration_id_mismatch",
                    f"orchestration_id {orchestration.orchestration_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    policy_result = validate_orchestration_policy(orchestration.policy)
    for issue in policy_result.issues:
        issues.append(issue)

    state_result = validate_orchestration_state(orchestration.state)
    for issue in state_result.issues:
        issues.append(issue)

    # Participant integrity: unique participants, valid references.
    participant_ids: set[str] = set()
    for i, participant in enumerate(orchestration.participants):
        participant_result = validate_orchestration_participant(participant)
        for issue in participant_result.issues:
            issues.append(_issue(issue.code, f"Participant {i}: {issue.message}"))
        if participant.participant_id in participant_ids:
            issues.append(
                _issue(
                    "duplicate_participant",
                    f"Duplicate participant {participant.participant_id!r}.",
                )
            )
        participant_ids.add(participant.participant_id)

    # Stage integrity: unique stage ids, valid kinds, current stage resolves.
    stage_ids: set[str] = set()
    for i, stage in enumerate(orchestration.stages):
        stage_result = validate_orchestration_stage(stage)
        for issue in stage_result.issues:
            issues.append(_issue(issue.code, f"Stage {i}: {issue.message}"))
        if stage.stage_id in stage_ids:
            issues.append(
                _issue(
                    "duplicate_stage_id",
                    f"Duplicate stage_id {stage.stage_id!r}.",
                )
            )
        stage_ids.add(stage.stage_id)

    if orchestration.current_stage and orchestration.stages:
        if orchestration.current_stage not in stage_ids:
            issues.append(
                _issue(
                    "current_stage_unresolved",
                    f"current_stage {orchestration.current_stage!r} does not "
                    f"resolve to a stage.",
                )
            )

    if orchestration.current_stage and not orchestration.stages:
        issues.append(
            _issue(
                "current_stage_without_stages",
                "current_stage must not be set when no stages exist.",
            )
        )

    # Transition integrity: unique ids, resolving stages, no terminal sources.
    transition_ids: set[str] = set()
    for i, transition in enumerate(orchestration.transitions):
        transition_result = validate_orchestration_transition(transition)
        for issue in transition_result.issues:
            issues.append(_issue(issue.code, f"Transition {i}: {issue.message}"))
        if transition.transition_id in transition_ids:
            issues.append(
                _issue(
                    "duplicate_transition_id",
                    f"Duplicate transition_id {transition.transition_id!r}.",
                )
            )
        transition_ids.add(transition.transition_id)

        if orchestration.stages:
            if transition.source_stage not in stage_ids:
                issues.append(
                    _issue(
                        "transition_source_unresolved",
                        f"Transition {i}: source_stage {transition.source_stage!r} "
                        f"does not resolve to a stage.",
                    )
                )
            if transition.destination_stage not in stage_ids:
                issues.append(
                    _issue(
                        "transition_destination_unresolved",
                        f"Transition {i}: destination_stage "
                        f"{transition.destination_stage!r} does not resolve to a "
                        f"stage.",
                    )
                )
            source_stage = next(
                (
                    stage
                    for stage in orchestration.stages
                    if stage.stage_id == transition.source_stage
                ),
                None,
            )
            if source_stage is not None and source_stage.kind in (
                OrchestrationStageKind.COMPLETED,
            ):
                issues.append(
                    _issue(
                        "terminal_stage_regressed",
                        f"Transition {i}: cannot leave terminal stage "
                        f"{transition.source_stage!r}.",
                    )
                )

    # Summary consistency.
    computed_summary = compute_summary(orchestration)
    if not _summary_fields_match(orchestration.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Orchestration.summary must match the derived summary.",
            )
        )
    summary_result = validate_orchestration_summary(orchestration.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
