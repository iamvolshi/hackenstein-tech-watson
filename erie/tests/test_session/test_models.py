"""Tests for session models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.session.models import (
    Session,
    SessionParticipant,
    SessionParticipantKind,
    SessionScope,
    SessionState,
    SessionSummary,
)


def _participant(participant_id: str = "participant_1") -> SessionParticipant:
    return SessionParticipant(
        participant_id=participant_id,
        kind=SessionParticipantKind.WORKFLOW,
        reference="workflow_1",
    )


class TestSessionState:
    def test_members(self) -> None:
        expected = {
            "created",
            "active",
            "waiting",
            "paused",
            "completed",
            "failed",
            "cancelled",
        }
        assert {s.value for s in SessionState} == expected


class TestSessionScope:
    def test_members(self) -> None:
        expected = {"investigation", "case", "project", "organization"}
        assert {s.value for s in SessionScope} == expected


class TestSessionParticipant:
    def test_construct(self) -> None:
        participant = _participant()
        assert participant.kind == SessionParticipantKind.WORKFLOW
        assert participant.reference == "workflow_1"

    def test_rejects_empty_participant_id(self) -> None:
        with pytest.raises(ValueError, match="participant_id is required"):
            SessionParticipant(
                participant_id="",
                kind=SessionParticipantKind.DECISION,
                reference="r1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            SessionParticipant(
                participant_id="p1",
                kind="bogus",  # type: ignore[arg-type]
                reference="r1",
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            SessionParticipant(
                participant_id="p1",
                kind=SessionParticipantKind.DECISION,
                reference="",
            )

    def test_frozen(self) -> None:
        participant = _participant()
        with pytest.raises(AttributeError):
            participant.reference = "y"  # type: ignore[misc]


class TestSessionSummary:
    def test_defaults(self) -> None:
        summary = SessionSummary()
        assert summary.current_state == SessionState.CREATED
        assert summary.participant_count == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            SessionSummary(decision_count=-1)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            SessionSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = SessionSummary()
        with pytest.raises(AttributeError):
            summary.workflow_count = 2  # type: ignore[misc]


class TestSession:
    def test_construct(self) -> None:
        session = Session(
            session_id="session_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
            scope=SessionScope.INVESTIGATION,
        )
        assert session.state == SessionState.CREATED
        assert session.participants == ()

    def test_str(self) -> None:
        session = Session(
            session_id="session_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
            scope=SessionScope.INVESTIGATION,
        )
        assert str(session) == "session_abc"

    def test_frozen(self) -> None:
        session = Session(
            session_id="session_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
            scope=SessionScope.INVESTIGATION,
        )
        with pytest.raises(AttributeError):
            session.state = SessionState.ACTIVE  # type: ignore[misc]
