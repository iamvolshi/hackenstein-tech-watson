"""Tests for the session package — exports and integration."""

from __future__ import annotations

import erie.session as session_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(session_pkg, "SessionIdentity")
        assert hasattr(session_pkg, "canonical_session_id")
        assert hasattr(session_pkg, "session_identity")
        assert hasattr(session_pkg, "is_session_id")
        assert hasattr(session_pkg, "SESSION_PREFIX")
        assert hasattr(session_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(session_pkg, "Session")
        assert hasattr(session_pkg, "SessionState")
        assert hasattr(session_pkg, "SessionScope")
        assert hasattr(session_pkg, "SessionParticipant")
        assert hasattr(session_pkg, "SessionParticipantKind")
        assert hasattr(session_pkg, "SessionSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(session_pkg, "create_session")
        assert hasattr(session_pkg, "create_identity")
        assert hasattr(session_pkg, "attach_workflow")
        assert hasattr(session_pkg, "attach_strategy")
        assert hasattr(session_pkg, "attach_decision")
        assert hasattr(session_pkg, "attach_context")
        assert hasattr(session_pkg, "change_state")
        assert hasattr(session_pkg, "derive_summary")
        assert hasattr(session_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(session_pkg, "STATE_TRANSITIONS")
        assert hasattr(session_pkg, "ValidationIssue")
        assert hasattr(session_pkg, "ValidationResult")
        assert hasattr(session_pkg, "validate_session")
        assert hasattr(session_pkg, "validate_session_participant")
        assert hasattr(session_pkg, "validate_state_transition")

    def test_contract_exports(self) -> None:
        assert hasattr(session_pkg, "SessionEngine")
        assert hasattr(session_pkg, "SessionRepository")
        assert hasattr(session_pkg, "SessionValidator")
        assert hasattr(session_pkg, "SessionIdentityProvider")
        assert hasattr(session_pkg, "create_session_for_investigation")
        assert hasattr(session_pkg, "get_session")
        assert hasattr(session_pkg, "upsert_session")

    def test_exception_exports(self) -> None:
        assert hasattr(session_pkg, "SessionError")
        assert hasattr(session_pkg, "SessionValidationError")
        assert hasattr(session_pkg, "SessionIdentityError")
        assert hasattr(session_pkg, "SessionCompositionError")
        assert hasattr(session_pkg, "SessionStateError")
        assert hasattr(session_pkg, "SessionNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.decision import (
            DecisionChoice,
            DecisionType,
            create_decision,
        )
        from erie.investigation import create_investigation
        from erie.planning import build_plan
        from erie.session import (
            attach_context,
            attach_decision,
            attach_strategy,
            attach_workflow,
            change_state,
            create_session,
            derive_summary,
            validate,
        )
        from erie.session.models import SessionScope, SessionState
        from erie.strategy import StrategyCandidate, select_strategy

        # Build the engine objects the session will reference.
        inv = create_investigation("integration-session")
        plan = build_plan(inv)
        strategy = select_strategy(
            inv,
            (
                StrategyCandidate(candidate_id="candidate_a", plan=plan),
                StrategyCandidate(candidate_id="candidate_b", plan=plan),
            ),
        )
        decision = create_decision(
            DecisionChoice(
                choice_id="choice_1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference=strategy.decision.selected_candidate_id,
                rationale="Highest score.",
            )
        )

        # Open a bounded session.
        session = create_session(inv, scope=SessionScope.PROJECT)
        session = attach_workflow(session, "workflow_1")
        session = attach_strategy(session, strategy.strategy_id)
        session = attach_decision(session, decision.decision_id)
        session = attach_context(session, "context_1")

        summary = derive_summary(session)
        assert summary.workflow_count == 1
        assert summary.strategy_count == 1
        assert summary.decision_count == 1
        assert summary.context_count == 1
        assert validate(session).valid

        # Drive the session through its lifecycle.
        session = change_state(session, SessionState.ACTIVE)
        session = change_state(session, SessionState.COMPLETED)
        assert session.state == SessionState.COMPLETED
        assert validate(session).valid

        # The session holds references only — the investigation is untouched.
        assert len(inv.references) == 0
