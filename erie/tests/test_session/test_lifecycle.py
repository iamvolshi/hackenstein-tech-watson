"""Tests for session lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.session import (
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
from erie.session.exceptions import (
    SessionCompositionError,
    SessionIdentityError,
    SessionStateError,
)
from erie.session.models import (
    Session,
    SessionIdentity,
    SessionParticipantKind,
    SessionScope,
    SessionState,
    SessionSummary,
)
from erie.session.validation import validate_session


def _session() -> Session:
    inv = create_investigation("case-session")
    return create_session(inv, scope=SessionScope.CASE)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("case-1") == create_identity("case-1")

    def test_prefix(self) -> None:
        assert create_identity("case-1").startswith("session_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(SessionIdentityError, match="required"):
            create_identity("")


class TestCreateSession:
    def test_creates_session(self) -> None:
        session = _session()
        assert isinstance(session, Session)
        assert session.state == SessionState.CREATED
        assert session.scope == SessionScope.CASE

    def test_investigation_participant(self) -> None:
        session = _session()
        investigation_participants = [
            p for p in session.participants if p.kind == SessionParticipantKind.INVESTIGATION
        ]
        assert len(investigation_participants) == 1
        assert investigation_participants[0].reference == session.investigation_canonical_id

    def test_deterministic(self) -> None:
        inv = create_investigation("case-session")
        s1 = create_session(inv)
        s2 = create_session(inv)
        assert s1.session_id == s2.session_id
        assert s1.summary == s2.summary

    def test_rejects_none_investigation(self) -> None:
        with pytest.raises(SessionCompositionError, match="None"):
            create_session(None)  # type: ignore[arg-type]

    def test_schema_version_two_validation(self) -> None:
        inv = create_investigation("case-session")
        session = create_session(inv, schema_version=2)
        assert session.schema_version == 2
        assert session.session_id != create_session(inv).session_id
        assert validate_session(session).valid


class TestAttachWorkflow:
    def test_attaches_workflow(self) -> None:
        session = _session()
        updated = attach_workflow(session, "workflow_1")
        assert updated.summary.workflow_count == 1

    def test_multiple_workflows(self) -> None:
        session = _session()
        session = attach_workflow(session, "workflow_1")
        updated = attach_workflow(session, "workflow_2")
        assert updated.summary.workflow_count == 2

    def test_no_duplicate_reference(self) -> None:
        session = _session()
        session = attach_workflow(session, "workflow_1")
        updated = attach_workflow(session, "workflow_1")
        assert updated.summary.workflow_count == 1

    def test_immutable(self) -> None:
        session = _session()
        attach_workflow(session, "workflow_1")
        assert session.summary.workflow_count == 0


class TestAttachStrategy:
    def test_attaches_strategy(self) -> None:
        session = _session()
        updated = attach_strategy(session, "strategy_1")
        assert updated.summary.strategy_count == 1

    def test_replaces_single_strategy(self) -> None:
        session = _session()
        session = attach_strategy(session, "strategy_1")
        updated = attach_strategy(session, "strategy_2")
        assert updated.summary.strategy_count == 1
        strategies = [
            p.reference for p in updated.participants if p.kind == SessionParticipantKind.STRATEGY
        ]
        assert strategies == ["strategy_2"]

    def test_immutable(self) -> None:
        session = _session()
        attach_strategy(session, "strategy_1")
        assert session.summary.strategy_count == 0


class TestAttachDecision:
    def test_attaches_decisions(self) -> None:
        session = _session()
        session = attach_decision(session, "decision_1")
        updated = attach_decision(session, "decision_2")
        assert updated.summary.decision_count == 2

    def test_no_duplicate_reference(self) -> None:
        session = _session()
        session = attach_decision(session, "decision_1")
        updated = attach_decision(session, "decision_1")
        assert updated.summary.decision_count == 1


class TestAttachContext:
    def test_attaches_context(self) -> None:
        session = _session()
        updated = attach_context(session, "context_1")
        assert updated.summary.context_count == 1

    def test_replaces_single_context(self) -> None:
        session = _session()
        session = attach_context(session, "context_1")
        updated = attach_context(session, "context_2")
        assert updated.summary.context_count == 1
        contexts = [
            p.reference for p in updated.participants if p.kind == SessionParticipantKind.CONTEXT
        ]
        assert contexts == ["context_2"]


class TestChangeState:
    def test_advances_state(self) -> None:
        session = _session()
        updated = change_state(session, SessionState.ACTIVE)
        assert updated.state == SessionState.ACTIVE
        assert updated.summary.current_state == SessionState.ACTIVE

    def test_invalid_transition(self) -> None:
        session = _session()
        with pytest.raises(SessionStateError, match="not a valid transition"):
            change_state(session, SessionState.COMPLETED)

    def test_terminal_no_regress(self) -> None:
        session = _session()
        session = change_state(session, SessionState.CANCELLED)
        with pytest.raises(SessionStateError, match="not a valid transition"):
            change_state(session, SessionState.ACTIVE)

    def test_immutable(self) -> None:
        session = _session()
        change_state(session, SessionState.ACTIVE)
        assert session.state == SessionState.CREATED


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        session = _session()
        session = attach_workflow(session, "workflow_1")
        session = attach_decision(session, "decision_1")
        summary = derive_summary(session)
        assert isinstance(summary, SessionSummary)
        assert summary.workflow_count == 1
        assert summary.decision_count == 1
        assert summary.active_investigation == session.investigation_id

    def test_rejects_none(self) -> None:
        with pytest.raises(SessionCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_session(self) -> None:
        assert validate(_session()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        session = _session()
        identity = SessionIdentity(
            session_id=session.session_id,
            investigation_id=session.investigation_id,
            investigation_canonical_id=session.investigation_canonical_id,
        )
        assert validate(identity).valid

    def test_participant(self) -> None:
        session = _session()
        assert validate(session.participants[0]).valid

    def test_summary(self) -> None:
        assert validate(derive_summary(_session())).valid
