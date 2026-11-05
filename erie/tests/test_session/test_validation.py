"""Tests for session validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.session import attach_strategy, create_session
from erie.session.identity import canonical_session_id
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
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_state_transition,
    validate_session,
    validate_session_identity,
    validate_session_participant,
    validate_session_summary,
    validate_state_transition,
)


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestStateTransitions:
    def test_valid_transitions(self) -> None:
        assert is_valid_state_transition(SessionState.CREATED, SessionState.ACTIVE)
        assert is_valid_state_transition(SessionState.ACTIVE, SessionState.COMPLETED)
        assert is_valid_state_transition(SessionState.ACTIVE, SessionState.FAILED)
        assert is_valid_state_transition(SessionState.ACTIVE, SessionState.PAUSED)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_state_transition(SessionState.CREATED, SessionState.COMPLETED)
        assert not is_valid_state_transition(SessionState.COMPLETED, SessionState.ACTIVE)
        assert not is_valid_state_transition(SessionState.CANCELLED, SessionState.ACTIVE)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (
            SessionState.COMPLETED,
            SessionState.FAILED,
            SessionState.CANCELLED,
        ):
            assert STATE_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(SessionState.COMPLETED, SessionState.ACTIVE)
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = SessionIdentity(
            session_id=canonical_session_id("case-1"),
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert validate_session_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_session_identity(None).valid

    def test_wrong_session_id(self) -> None:
        identity = SessionIdentity(
            session_id="session_wrong",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        result = validate_session_identity(identity)
        assert not result.valid
        assert any(i.code == "session_id_mismatch" for i in result.issues)


class TestValidateParticipant:
    def test_valid(self) -> None:
        participant = SessionParticipant(
            participant_id="p1",
            kind=SessionParticipantKind.DECISION,
            reference="decision_1",
        )
        assert validate_session_participant(participant).valid

    def test_null(self) -> None:
        assert not validate_session_participant(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            SessionParticipant(
                participant_id="p1",
                kind=SessionParticipantKind.DECISION,
                reference="",
            )


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = SessionSummary(
            session_id="s1",
            scope=SessionScope.CASE,
            current_state=SessionState.ACTIVE,
            active_investigation="case-1",
            workflow_count=2,
        )
        assert validate_session_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            SessionSummary(participant_count=-1)


class TestValidateSession:
    def test_valid_created(self) -> None:
        inv = create_investigation("case-valid")
        session = create_session(inv)
        assert validate_session(session).valid

    def test_valid_with_participants(self) -> None:
        inv = create_investigation("case-valid")
        session = create_session(inv)
        from erie.session import attach_decision

        session = attach_decision(session, "decision_1")
        assert validate_session(session).valid

    def test_null(self) -> None:
        assert not validate_session(None).valid

    def test_mismatched_session_id(self) -> None:
        session = Session(
            session_id="session_wrong",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
            scope=SessionScope.INVESTIGATION,
        )
        result = validate_session(session)
        assert not result.valid
        assert any(i.code == "session_id_mismatch" for i in result.issues)

    def test_no_investigation_participant(self) -> None:
        inv = create_investigation("case-noinv")
        session = create_session(inv)
        session = Session(
            session_id=session.session_id,
            investigation_id=session.investigation_id,
            investigation_canonical_id=session.investigation_canonical_id,
            scope=session.scope,
            state=session.state,
            participants=(),
            summary=session.summary,
        )
        result = validate_session(session)
        assert not result.valid
        assert any(i.code == "investigation_participant_count" for i in result.issues)

    def test_duplicate_strategy(self) -> None:
        inv = create_investigation("case-dup")
        session = create_session(inv)
        session = attach_strategy(session, "strategy_1")
        session = Session(
            session_id=session.session_id,
            investigation_id=session.investigation_id,
            investigation_canonical_id=session.investigation_canonical_id,
            scope=session.scope,
            state=session.state,
            participants=session.participants
            + (
                SessionParticipant(
                    participant_id="participant_strategy_2",
                    kind=SessionParticipantKind.STRATEGY,
                    reference="strategy_2",
                ),
            ),
            summary=session.summary,
        )
        result = validate_session(session)
        assert not result.valid
        assert any(i.code == "single_kind_duplicated" for i in result.issues)

    def test_investigation_reference_mismatch(self) -> None:
        inv = create_investigation("case-ref")
        session = create_session(inv)
        session = Session(
            session_id=session.session_id,
            investigation_id=session.investigation_id,
            investigation_canonical_id=session.investigation_canonical_id,
            scope=session.scope,
            state=session.state,
            participants=(
                SessionParticipant(
                    participant_id="participant_investigation",
                    kind=SessionParticipantKind.INVESTIGATION,
                    reference="investigation_wrong",
                ),
            ),
            summary=session.summary,
        )
        result = validate_session(session)
        assert not result.valid
        assert any(i.code == "investigation_reference_mismatch" for i in result.issues)

    def test_summary_consistency(self) -> None:
        inv = create_investigation("case-sum")
        session = create_session(inv)
        session = Session(
            session_id=session.session_id,
            investigation_id=session.investigation_id,
            investigation_canonical_id=session.investigation_canonical_id,
            scope=session.scope,
            state=session.state,
            participants=session.participants,
            summary=SessionSummary(),
        )
        result = validate_session(session)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
