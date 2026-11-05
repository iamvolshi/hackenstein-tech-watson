"""Session-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no authentication, no
execution, no agents.

The Session engine represents one bounded engine lifecycle. It composes
references to investigations, workflows, strategies, decisions, and context —
it never performs or schedules work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.session.exceptions import (
    SessionCompositionError,
    SessionStateError,
    SessionValidationError,
)
from erie.session.identity import (
    canonical_session_id as _canonical_session_id,
)
from erie.session.identity import session_identity
from erie.session.models import (
    Session,
    SessionIdentity,
    SessionParticipant,
    SessionParticipantKind,
    SessionScope,
    SessionState,
    SessionSummary,
)
from erie.session.validation import (
    compute_summary,
    validate_session,
    validate_session_identity,
    validate_session_participant,
    validate_session_summary,
    validate_state_transition,
)

__all__ = [
    "create_session",
    "create_identity",
    "attach_workflow",
    "attach_strategy",
    "attach_decision",
    "attach_context",
    "change_state",
    "derive_summary",
    "validate",
]

_SINGLE_KINDS = frozenset(
    {SessionParticipantKind.STRATEGY, SessionParticipantKind.CONTEXT}
)


def create_identity(
    investigation_id: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic session_id for an investigation.

    Raises :class:`SessionIdentityError` if the investigation id is missing.
    """
    return _canonical_session_id(investigation_id, schema_version=schema_version)


def _rebuild_session(session: Session, **overrides: Any) -> Session:
    """Return a new Session with selected fields overridden (immutable)."""
    return Session(
        session_id=overrides.get("session_id", session.session_id),
        investigation_id=overrides.get("investigation_id", session.investigation_id),
        investigation_canonical_id=overrides.get(
            "investigation_canonical_id", session.investigation_canonical_id
        ),
        scope=overrides.get("scope", session.scope),
        state=overrides.get("state", session.state),
        participants=overrides.get("participants", session.participants),
        summary=overrides.get("summary", session.summary),
        metadata=deepcopy(overrides.get("metadata", session.metadata)),
        schema_version=overrides.get("schema_version", session.schema_version),
    )


def _finalize(session: Session) -> Session:
    """Rebuild a session with its derived summary and validate it."""
    rebuilt = _rebuild_session(session, summary=compute_summary(session))

    result = validate_session(rebuilt)
    if not result.valid:
        raise SessionValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_session(
    investigation: Investigation | CanonicalInvestigation,
    *,
    scope: SessionScope = SessionScope.INVESTIGATION,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Session:
    """Create a deterministic :class:`Session` for an investigation.

    The session owns a single investigation reference (its active
    investigation) and starts in state ``created``.
    """
    if investigation is None:
        raise SessionCompositionError("Cannot create a session for a None investigation.")

    identity = session_identity(investigation, schema_version=schema_version)

    investigation_participant = SessionParticipant(
        participant_id="participant_investigation",
        kind=SessionParticipantKind.INVESTIGATION,
        reference=identity.investigation_canonical_id,
        description="Active investigation.",
    )

    session = Session(
        session_id=identity.session_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        scope=scope,
        state=SessionState.CREATED,
        participants=(investigation_participant,),
        summary=SessionSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(session)


def _attach_participant(
    session: Session,
    kind: SessionParticipantKind,
    reference: str,
    *,
    participant_id: str | None,
    description: str | None,
) -> Session:
    if not reference or not str(reference).strip():
        raise SessionCompositionError(
            f"A reference is required to attach a {kind.value}."
        )

    resolved_participant_id = (
        participant_id if participant_id is not None else f"participant_{kind.value}_{reference}"
    )
    participant = SessionParticipant(
        participant_id=resolved_participant_id,
        kind=kind,
        reference=reference,
        description=description if description is not None else "",
    )

    participant_result = validate_session_participant(participant)
    if not participant_result.valid:
        raise SessionCompositionError(
            "; ".join(i.message for i in participant_result.issues)
        )

    retained = [
        existing
        for existing in session.participants
        if not (
            (existing.kind == kind and existing.reference == reference)
            or (kind in _SINGLE_KINDS and existing.kind == kind)
        )
    ]
    new_participants = tuple(retained) + (participant,)
    return _finalize(_rebuild_session(session, participants=new_participants))


def attach_workflow(
    session: Session,
    reference: str,
    *,
    participant_id: str | None = None,
    description: str | None = None,
) -> Session:
    """Return a new :class:`Session` with a workflow reference attached.

    The same workflow reference is never duplicated.
    """
    if session is None:
        raise SessionCompositionError("Cannot attach to a None session.")
    return _attach_participant(
        session, SessionParticipantKind.WORKFLOW, reference,
        participant_id=participant_id, description=description,
    )


def attach_strategy(
    session: Session,
    reference: str,
    *,
    participant_id: str | None = None,
    description: str | None = None,
) -> Session:
    """Return a new :class:`Session` with a strategy reference attached.

    A session holds at most one strategy; attaching a new one replaces it.
    """
    if session is None:
        raise SessionCompositionError("Cannot attach to a None session.")
    return _attach_participant(
        session, SessionParticipantKind.STRATEGY, reference,
        participant_id=participant_id, description=description,
    )


def attach_decision(
    session: Session,
    reference: str,
    *,
    participant_id: str | None = None,
    description: str | None = None,
) -> Session:
    """Return a new :class:`Session` with a decision reference attached.

    The same decision reference is never duplicated.
    """
    if session is None:
        raise SessionCompositionError("Cannot attach to a None session.")
    return _attach_participant(
        session, SessionParticipantKind.DECISION, reference,
        participant_id=participant_id, description=description,
    )


def attach_context(
    session: Session,
    reference: str,
    *,
    participant_id: str | None = None,
    description: str | None = None,
) -> Session:
    """Return a new :class:`Session` with a context reference attached.

    A session holds at most one context; attaching a new one replaces it.
    """
    if session is None:
        raise SessionCompositionError("Cannot attach to a None session.")
    return _attach_participant(
        session, SessionParticipantKind.CONTEXT, reference,
        participant_id=participant_id, description=description,
    )


def change_state(
    session: Session,
    state: SessionState,
) -> Session:
    """Return a new :class:`Session` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    """
    if session is None:
        raise SessionCompositionError("Cannot change state on None.")

    transition = validate_state_transition(session.state, state)
    if not transition.valid:
        raise SessionStateError("; ".join(i.message for i in transition.issues))

    return _finalize(_rebuild_session(session, state=state))


def derive_summary(session: Session) -> SessionSummary:
    """Derive the immutable :class:`SessionSummary` for a session.

    Summary is derived only.
    """
    if session is None:
        raise SessionCompositionError("Cannot derive a summary for None.")
    return compute_summary(session)


def validate(
    obj: (
        Session | SessionParticipant | SessionSummary | SessionIdentity | None
    ),
) -> Any:
    """Validate a session object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.session.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Session):
        return validate_session(obj)
    if isinstance(obj, SessionParticipant):
        return validate_session_participant(obj)
    if isinstance(obj, SessionSummary):
        return validate_session_summary(obj)
    if isinstance(obj, SessionIdentity):
        return validate_session_identity(obj)
    return ValidationResult.ok()
