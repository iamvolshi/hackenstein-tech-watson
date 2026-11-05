"""Tests for the decision package — exports and integration."""

from __future__ import annotations

import erie.decision as decision_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(decision_pkg, "DecisionIdentity")
        assert hasattr(decision_pkg, "canonical_decision_id")
        assert hasattr(decision_pkg, "decision_identity")
        assert hasattr(decision_pkg, "is_decision_id")
        assert hasattr(decision_pkg, "DECISION_PREFIX")
        assert hasattr(decision_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(decision_pkg, "Decision")
        assert hasattr(decision_pkg, "DecisionType")
        assert hasattr(decision_pkg, "DecisionChoice")
        assert hasattr(decision_pkg, "DecisionAlternative")
        assert hasattr(decision_pkg, "DecisionEvidence")
        assert hasattr(decision_pkg, "DecisionEvidenceSource")
        assert hasattr(decision_pkg, "DecisionJustification")
        assert hasattr(decision_pkg, "DecisionConfidence")
        assert hasattr(decision_pkg, "DecisionSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(decision_pkg, "create_decision")
        assert hasattr(decision_pkg, "create_identity")
        assert hasattr(decision_pkg, "add_alternative")
        assert hasattr(decision_pkg, "attach_evidence")
        assert hasattr(decision_pkg, "attach_justification")
        assert hasattr(decision_pkg, "set_confidence")
        assert hasattr(decision_pkg, "derive_confidence")
        assert hasattr(decision_pkg, "derive_summary")
        assert hasattr(decision_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(decision_pkg, "ValidationIssue")
        assert hasattr(decision_pkg, "ValidationResult")
        assert hasattr(decision_pkg, "validate_decision")
        assert hasattr(decision_pkg, "validate_decision_choice")
        assert hasattr(decision_pkg, "validate_decision_evidence")
        assert hasattr(decision_pkg, "validate_decision_justification")

    def test_contract_exports(self) -> None:
        assert hasattr(decision_pkg, "DecisionEngine")
        assert hasattr(decision_pkg, "DecisionRepository")
        assert hasattr(decision_pkg, "DecisionValidator")
        assert hasattr(decision_pkg, "DecisionIdentityProvider")
        assert hasattr(decision_pkg, "create_decision_record")
        assert hasattr(decision_pkg, "get_decision")
        assert hasattr(decision_pkg, "upsert_decision")

    def test_exception_exports(self) -> None:
        assert hasattr(decision_pkg, "DecisionError")
        assert hasattr(decision_pkg, "DecisionValidationError")
        assert hasattr(decision_pkg, "DecisionIdentityError")
        assert hasattr(decision_pkg, "DecisionCompositionError")
        assert hasattr(decision_pkg, "DecisionNotFoundError")


class TestIntegration:
    def test_strategy_selection_recorded(self) -> None:
        from erie.decision import (
            add_alternative,
            attach_evidence,
            attach_justification,
            create_decision,
            validate,
        )
        from erie.decision.models import (
            DecisionAlternative,
            DecisionChoice,
            DecisionEvidence,
            DecisionEvidenceSource,
            DecisionJustification,
            DecisionType,
        )
        from erie.investigation import create_investigation
        from erie.planning import build_plan
        from erie.strategy import StrategyCandidate, select_strategy

        inv = create_investigation("integration-decision")
        plan_a = build_plan(inv)
        plan_b = build_plan(inv)
        strategy = select_strategy(
            inv,
            (
                StrategyCandidate(candidate_id="candidate_a", plan=plan_a),
                StrategyCandidate(candidate_id="candidate_b", plan=plan_b),
            ),
        )
        selected = strategy.decision.selected_candidate_id

        # Record the strategy selection as a canonical decision.
        decision = create_decision(
            DecisionChoice(
                choice_id="choice_strategy",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference=selected,
                rationale="Highest-ranked candidate selected.",
            )
        )
        decision = add_alternative(
            decision,
            DecisionAlternative(
                alternative_id="alt_rejected",
                reference=strategy.decision.rejected_candidate_ids[0],
                reason_not_selected="Lower overall score.",
            ),
        )
        decision = attach_evidence(
            decision,
            DecisionEvidence(
                evidence_id="ev_strategy",
                reference=strategy.strategy_id,
                source=DecisionEvidenceSource.STRATEGY,
            ),
        )
        decision = attach_justification(
            decision,
            DecisionJustification(
                justification_id="just_strategy",
                supporting_strategy=(strategy.strategy_id,),
                explanation="Selection is deterministic and traceable.",
            ),
        )

        assert decision.decision_type == DecisionType.SELECT_STRATEGY
        assert decision.choice.selected_reference == selected
        assert len(decision.alternatives) == 1
        assert len(decision.evidence) == 1
        assert decision.confidence is not None
        assert decision.summary.evidence_count == 1
        assert validate(decision).valid
        assert decision.summary == decision_pkg.compute_summary(decision)
