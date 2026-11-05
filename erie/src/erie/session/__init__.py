"""ERIE Session Domain.

The Session Domain answers one question:

  "What bounded engine activity is currently occurring?"

A Session is an engine concept — not a chat session, browser session, user
session, or authentication session. It represents one bounded investigation
lifecycle. A Session owns references to one Investigation, zero or more
Workflows, zero or one Strategy, zero or more Decisions, and zero or one
Context. It owns no copies — only references.

Session references the engine domains (investigation, workflow, strategy,
decision, context, memory) but owns none of them.

Identity is deterministic: session_id = "session_" + sha256(investigation_id +
"|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no
storage ids.

Session represents bounded engine activity only. It introduces no
authentication, users, browser sessions, chat history, UI, storage, Firestore,
HTTP, orchestration, or execution.

Architecture:
  - ``erie.session`` (this package) — engine domain implementation:
    immutable session models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.session.contracts import (
    SessionEngine,
    SessionIdentityProvider,
    SessionRepository,
    SessionValidator,
    canonical_session_id,
    create_session_for_investigation,
    get_session,
    is_session_id,
    upsert_session,
)
from erie.session.exceptions import (
    SessionCompositionError,
    SessionError,
    SessionIdentityError,
    SessionNotFoundError,
    SessionStateError,
    SessionValidationError,
)
from erie.session.identity import (
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    SESSION_PREFIX,
    SessionIdentity,
    normalize_investigation_id,
    session_identity,
)
from erie.session.lifecycle import (
    attach_context,
    attach_decision,
    attach_strategy,
    attach_workflow,
    change_state,
    create_identity,
    create_session,
    derive_summary,
    validate,
)
from erie.session.models import (
    Session,
    SessionParticipant,
    SessionParticipantKind,
    SessionScope,
    SessionState,
    SessionSummary,
)
from erie.session.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    compute_summary,
    is_valid_state_transition,
    validate_session,
    validate_session_identity,
    validate_session_participant,
    validate_session_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "SESSION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "SessionIdentity",
    "canonical_session_id",
    "session_identity",
    "normalize_investigation_id",
    "is_session_id",
    # Models
    "Session",
    "SessionState",
    "SessionScope",
    "SessionParticipant",
    "SessionParticipantKind",
    "SessionSummary",
    # Lifecycle
    "create_session",
    "create_identity",
    "attach_workflow",
    "attach_strategy",
    "attach_decision",
    "attach_context",
    "change_state",
    "derive_summary",
    "validate",
    # Validation
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "validate_session",
    "validate_session_identity",
    "validate_session_participant",
    "validate_session_summary",
    "validate_state_transition",
    "is_valid_state_transition",
    "compute_summary",
    # Contracts
    "SessionEngine",
    "SessionRepository",
    "SessionValidator",
    "SessionIdentityProvider",
    "create_session_for_investigation",
    "get_session",
    "upsert_session",
    # Exceptions
    "SessionError",
    "SessionValidationError",
    "SessionIdentityError",
    "SessionCompositionError",
    "SessionStateError",
    "SessionNotFoundError",
]
