"""Tests for decision validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.decision import create_decision
from erie.decision.identity import canonical_decision_id
from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionConfidence,
    DecisionEvidence,
    DecisionEvidenceSource,
    DecisionIdentity,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)
from erie.decision.validation import (
    ValidationIssue,
    ValidationResult,
    validate_decision,
    validate_decision_alternative,
    validate_decision_choice,
    validate_decision_confidence,
    validate_decision_evidence,
    validate_decision_identity,
    validate_decision_justification,
    validate_decision_summary,
)


def _choice(reference: str = "strategy_1") -> DecisionChoice:
    return DecisionChoice(
        choice_id="choice_1",
        decision_type=DecisionType.SELECT_STRATEGY,
        selected_reference=reference,
        rationale="Highest score.",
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


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = DecisionIdentity(
            decision_id=canonical_decision_id(DecisionType.SELECT_STRATEGY, "strategy_1"),
            decision_type=DecisionType.SELECT_STRATEGY,
            selected_reference="strategy_1",
        )
        assert validate_decision_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_decision_identity(None).valid

    def test_wrong_decision_id(self) -> None:
        identity = DecisionIdentity(
            decision_id="decision_wrong",
            decision_type=DecisionType.SELECT_STRATEGY,
            selected_reference="strategy_1",
        )
        result = validate_decision_identity(identity)
        assert not result.valid
        assert any(i.code == "decision_id_mismatch" for i in result.issues)


class TestValidateChoice:
    def test_valid(self) -> None:
        assert validate_decision_choice(_choice()).valid

    def test_null(self) -> None:
        assert not validate_decision_choice(None).valid

    def test_empty_rationale_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="rationale is required"):
            DecisionChoice(
                choice_id="c1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="s1",
                rationale="",
            )


class TestValidateAlternative:
    def test_valid(self) -> None:
        alternative = DecisionAlternative(
            alternative_id="a1",
            reference="candidate_a",
            reason_not_selected="Lower score.",
        )
        assert validate_decision_alternative(alternative).valid

    def test_null(self) -> None:
        assert not validate_decision_alternative(None).valid

    def test_empty_reason_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reason_not_selected is required"):
            DecisionAlternative(
                alternative_id="a1",
                reference="r1",
                reason_not_selected="",
            )


class TestValidateEvidence:
    def test_valid(self) -> None:
        evidence = DecisionEvidence(
            evidence_id="e1",
            reference="r1",
            source=DecisionEvidenceSource.STRATEGY,
        )
        assert validate_decision_evidence(evidence).valid

    def test_null(self) -> None:
        assert not validate_decision_evidence(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            DecisionEvidence(
                evidence_id="e1",
                reference="",
                source=DecisionEvidenceSource.EVIDENCE,
            )


class TestValidateJustification:
    def test_valid(self) -> None:
        justification = DecisionJustification(justification_id="j1")
        assert validate_decision_justification(justification).valid

    def test_null_ok(self) -> None:
        assert validate_decision_justification(None).valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="justification_id is required"):
            DecisionJustification(justification_id="")


class TestValidateConfidence:
    def test_valid(self) -> None:
        confidence = DecisionConfidence(level=0.8, method="m")
        assert validate_decision_confidence(confidence).valid

    def test_null_ok(self) -> None:
        assert validate_decision_confidence(None).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="level"):
            DecisionConfidence(level=2.0, method="m")


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = DecisionSummary(
            decision_id="d1",
            decision_type=DecisionType.SELECT_STRATEGY,
            confidence=0.8,
            selected_reference="s1",
            alternative_count=2,
            evidence_count=3,
        )
        assert validate_decision_summary(summary).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="confidence"):
            DecisionSummary(confidence=-0.1)


class TestValidateDecision:
    def test_valid_created(self) -> None:
        decision = create_decision(_choice())
        assert validate_decision(decision).valid

    def test_null(self) -> None:
        assert not validate_decision(None).valid

    def test_mismatched_decision_id(self) -> None:
        choice = _choice()
        decision = Decision(
            decision_id="decision_wrong",
            decision_type=choice.decision_type,
            choice=choice,
        )
        result = validate_decision(decision)
        assert not result.valid
        assert any(i.code == "decision_id_mismatch" for i in result.issues)

    def test_choice_type_mismatch(self) -> None:
        choice = _choice()
        decision = Decision(
            decision_id=canonical_decision_id(
                DecisionType.SELECT_STRATEGY, choice.selected_reference
            ),
            decision_type=DecisionType.COMPLETE_STEP,
            choice=choice,
        )
        result = validate_decision(decision)
        assert not result.valid
        assert any(i.code == "choice_type_mismatch" for i in result.issues)

    def test_alternative_matches_selected(self) -> None:
        choice = _choice(reference="strategy_1")
        alternative = DecisionAlternative(
            alternative_id="a1",
            reference="strategy_1",
            reason_not_selected="x",
        )
        decision = create_decision(choice)
        decision = Decision(
            decision_id=decision.decision_id,
            decision_type=decision.decision_type,
            choice=decision.choice,
            alternatives=(alternative,),
            evidence=decision.evidence,
            justification=decision.justification,
            confidence=decision.confidence,
            summary=decision.summary,
        )
        result = validate_decision(decision)
        assert not result.valid
        assert any(i.code == "alternative_matches_selected" for i in result.issues)

    def test_summary_consistency(self) -> None:
        decision = create_decision(_choice())
        decision = Decision(
            decision_id=decision.decision_id,
            decision_type=decision.decision_type,
            choice=decision.choice,
            alternatives=decision.alternatives,
            evidence=decision.evidence,
            justification=decision.justification,
            confidence=decision.confidence,
            summary=DecisionSummary(),
        )
        result = validate_decision(decision)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
