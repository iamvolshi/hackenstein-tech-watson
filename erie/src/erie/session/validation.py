"""Session-domain validation.

Engine invariants only. No infrastructure validation, no authentication/user
checks. Validation recomputes deterministic identity and checks structural
invariants: valid investigation reference, participant integrity, state
consistency, and summary consistency.

Terminal states (completed, failed, cancelled) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.session.identity import (
    canonical_session_id as _canonical_session_id,
)
from erie.session.identity import (
    normalize_investigation_id,
)
from erie.session.models import (
    Session,
    SessionIdentity,
    SessionParticipant,
    SessionParticipantKind,
    SessionScope,
    SessionState,
    SessionSummary,
)

__all__ = [
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "is_valid_state_transition",
    "validate_state_transition",
    "validate_session",
    "validate_session_identity",
    "validate_session_participant",
    "validate_session_summary",
]


STATE_TRANSITIONS: dict[SessionState, frozenset[SessionState]] = {
    SessionState.CREATED: frozenset({SessionState.ACTIVE, SessionState.CANCELLED}),
    SessionState.ACTIVE: frozenset({SessionState.WAITING, SessionState.PAUSED, SessionState.COMPLETED, SessionState.FAILED, SessionState.CANCELLED}),
    SessionState.WAITING: frozenset({SessionState.ACTIVE, SessionState.PAUSED, SessionState.CANCELLED}),
    SessionState.PAUSED: frozenset({SessionState.ACTIVE, SessionState.CANCELLED}),
    SessionState.COMPLETED: frozenset(),
    SessionState.FAILED: frozenset(),
    SessionState.CANCELLED: frozenset(),
}

_SINGLE_KINDS = frozenset(
    {
        SessionParticipantKind.INVESTIGATION,
        SessionParticipantKind.STRATEGY,
        SessionParticipantKind.CONTEXT,
    }
)


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a session object."""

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
    current: SessionState, next_state: SessionState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    return (
        isinstance(current, SessionState)
        and isinstance(next_state, SessionState)
        and next_state in STATE_TRANSITIONS[current]
    )


def validate_state_transition(
    current: SessionState, next_state: SessionState
) -> ValidationResult:
    """Validate a single session state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, SessionState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, SessionState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_state_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(session: Session) -> SessionSummary:
    """Derive the session summary deterministically from a session."""
    workflow_count = sum(
        1
        for participant in session.participants
        if participant.kind == SessionParticipantKind.WORKFLOW
    )
    strategy_count = sum(
        1
        for participant in session.participants
        if participant.kind == SessionParticipantKind.STRATEGY
    )
    decision_count = sum(
        1
        for participant in session.participants
        if participant.kind == SessionParticipantKind.DECISION
    )
    context_count = sum(
        1
        for participant in session.participants
        if participant.kind == SessionParticipantKind.CONTEXT
    )

    return SessionSummary(
        session_id=session.session_id,
        scope=session.scope,
        current_state=session.state,
        active_investigation=session.investigation_id,
        workflow_count=workflow_count,
        strategy_count=strategy_count,
        decision_count=decision_count,
        context_count=context_count,
        participant_count=len(session.participants),
    )


def validate_session_identity(identity: SessionIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`SessionIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "SessionIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.session_id or not identity.session_id.startswith("session_"):
        issues.append(
            _issue("invalid_session_id", "session_id must be a 'session_' id.")
        )

    if not identity.investigation_id or not str(identity.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if normalize_investigation_id(identity.investigation_id):
        expected = _canonical_session_id(
            identity.investigation_id, schema_version=identity.schema_version
        )
        if identity.session_id != expected:
            issues.append(
                _issue(
                    "session_id_mismatch",
                    f"session_id {identity.session_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_session_participant(
    participant: SessionParticipant | None,
) -> ValidationResult:
    """Validate a :class:`SessionParticipant`: id, kind, reference."""
    if participant is None:
        return ValidationResult.fail(
            _issue("missing_participant", "SessionParticipant must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not participant.participant_id or not str(participant.participant_id).strip():
        issues.append(
            _issue(
                "missing_participant_id",
                "SessionParticipant.participant_id is required.",
            )
        )

    if not isinstance(participant.kind, SessionParticipantKind):
        issues.append(
            _issue("invalid_kind", f"Unknown participant kind {participant.kind!r}.")
        )

    if not participant.reference or not str(participant.reference).strip():
        issues.append(
            _issue("missing_reference", "SessionParticipant.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_session_summary(summary: SessionSummary | None) -> ValidationResult:
    """Validate a :class:`SessionSummary`: counts and scope/state."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.scope, SessionScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {summary.scope!r}."))

    if not isinstance(summary.current_state, SessionState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    for name in (
        "workflow_count",
        "strategy_count",
        "decision_count",
        "context_count",
        "participant_count",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"SessionSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: SessionSummary, computed: SessionSummary) -> bool:
    return (
        stored.session_id == computed.session_id
        and stored.scope == computed.scope
        and stored.current_state == computed.current_state
        and stored.active_investigation == computed.active_investigation
        and stored.workflow_count == computed.workflow_count
        and stored.strategy_count == computed.strategy_count
        and stored.decision_count == computed.decision_count
        and stored.context_count == computed.context_count
        and stored.participant_count == computed.participant_count
    )


def validate_session(session: Session | None) -> ValidationResult:
    """Validate a :class:`Session`: identity, participants, state, summary."""
    if session is None:
        return ValidationResult.fail(
            _issue("missing_session", "Session must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not session.session_id or not session.session_id.startswith("session_"):
        issues.append(
            _issue("invalid_session_id", "session_id must be a 'session_' id.")
        )

    if not session.investigation_id or not str(session.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if normalize_investigation_id(session.investigation_id):
        expected = _canonical_session_id(
            session.investigation_id, schema_version=session.schema_version
        )
        if session.session_id != expected:
            issues.append(
                _issue(
                    "session_id_mismatch",
                    f"session_id {session.session_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(session.scope, SessionScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {session.scope!r}."))

    if not isinstance(session.state, SessionState):
        issues.append(_issue("invalid_state", f"Unknown state {session.state!r}."))

    # Participant integrity.
    participant_ids: set[str] = set()
    kind_counts: dict[SessionParticipantKind, int] = {}
    investigation_participants = 0
    for i, participant in enumerate(session.participants):
        participant_result = validate_session_participant(participant)
        for issue in participant_result.issues:
            issues.append(_issue(issue.code, f"Participant {i}: {issue.message}"))
        if participant.participant_id in participant_ids:
            issues.append(
                _issue(
                    "duplicate_participant_id",
                    f"Duplicate participant_id {participant.participant_id!r}.",
                )
            )
        participant_ids.add(participant.participant_id)
        kind_counts[participant.kind] = kind_counts.get(participant.kind, 0) + 1
        if participant.kind == SessionParticipantKind.INVESTIGATION:
            investigation_participants += 1

    # Exactly one investigation participant, matching the session.
    if investigation_participants != 1:
        issues.append(
            _issue(
                "investigation_participant_count",
                "A session must have exactly one investigation participant.",
            )
        )
    else:
        investigation = next(
            participant
            for participant in session.participants
            if participant.kind == SessionParticipantKind.INVESTIGATION
        )
        if investigation.reference != session.investigation_canonical_id:
            issues.append(
                _issue(
                    "investigation_reference_mismatch",
                    "The investigation participant must reference the session investigation.",
                )
            )

    for kind in _SINGLE_KINDS:
        if kind_counts.get(kind, 0) > 1:
            issues.append(
                _issue(
                    "single_kind_duplicated",
                    f"A session must have at most one {kind.value} participant.",
                )
            )

    # Summary consistency.
    computed_summary = compute_summary(session)
    if not _summary_fields_match(session.summary, computed_summary):
        issues.append(
            _issue("summary_consistency", "Session.summary must match the derived summary.")
        )
    summary_result = validate_session_summary(session.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
