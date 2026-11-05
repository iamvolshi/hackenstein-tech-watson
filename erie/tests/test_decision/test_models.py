"""Tests for decision models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionConfidence,
    DecisionEvidence,
    DecisionEvidenceSource,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)


def _choice() -> DecisionChoice:
    return DecisionChoice(
        choice_id="choice_1",
        decision_type=DecisionType.SELECT_STRATEGY,
        selected_reference="strategy_1",
        rationale="Highest overall score.",
    )


class TestDecisionType:
    def test_members(self) -> None:
        assert DecisionType.SELECT_STRATEGY.value == "select_strategy"
        assert DecisionType.COMPLETE_STEP.value == "complete_step"


class TestDecisionChoice:
    def test_construct(self) -> None:
        choice = _choice()
        assert choice.choice_id == "choice_1"
        assert choice.selected_reference == "strategy_1"
        assert choice.rationale != ""

    def test_rejects_empty_choice_id(self) -> None:
        with pytest.raises(ValueError, match="choice_id is required"):
            DecisionChoice(
                choice_id="",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="s1",
                rationale="x",
            )

    def test_rejects_invalid_type(self) -> None:
        with pytest.raises(ValueError, match="decision_type"):
            DecisionChoice(
                choice_id="c1",
                decision_type="bogus",  # type: ignore[arg-type]
                selected_reference="s1",
                rationale="x",
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="selected_reference is required"):
            DecisionChoice(
                choice_id="c1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="",
                rationale="x",
            )

    def test_rejects_empty_rationale(self) -> None:
        with pytest.raises(ValueError, match="rationale is required"):
            DecisionChoice(
                choice_id="c1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="s1",
                rationale="",
            )

    def test_frozen(self) -> None:
        choice = _choice()
        with pytest.raises(AttributeError):
            choice.rationale = "changed"  # type: ignore[misc]


class TestDecisionAlternative:
    def test_construct(self) -> None:
        alternative = DecisionAlternative(
            alternative_id="alt_1",
            reference="candidate_a",
            reason_not_selected="Lower score.",
        )
        assert alternative.reference == "candidate_a"

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="alternative_id is required"):
            DecisionAlternative(
                alternative_id="",
                reference="r1",
                reason_not_selected="x",
            )

    def test_rejects_empty_reason(self) -> None:
        with pytest.raises(ValueError, match="reason_not_selected is required"):
            DecisionAlternative(
                alternative_id="a1",
                reference="r1",
                reason_not_selected="",
            )

    def test_frozen(self) -> None:
        alternative = DecisionAlternative(
            alternative_id="a1",
            reference="r1",
            reason_not_selected="x",
        )
        with pytest.raises(AttributeError):
            alternative.reference = "r2"  # type: ignore[misc]


class TestDecisionEvidence:
    def test_construct(self) -> None:
        evidence = DecisionEvidence(
            evidence_id="ev_1",
            reference="strategy_1",
            source=DecisionEvidenceSource.STRATEGY,
        )
        assert evidence.source == DecisionEvidenceSource.STRATEGY

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            DecisionEvidence(
                evidence_id="e1",
                reference="",
                source=DecisionEvidenceSource.REASONING,
            )

    def test_rejects_invalid_source(self) -> None:
        with pytest.raises(ValueError, match="source"):
            DecisionEvidence(
                evidence_id="e1",
                reference="r1",
                source="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        evidence = DecisionEvidence(
            evidence_id="e1",
            reference="r1",
            source=DecisionEvidenceSource.EVIDENCE,
        )
        with pytest.raises(AttributeError):
            evidence.source = DecisionEvidenceSource.CLAIM  # type: ignore[misc]


class TestDecisionJustification:
    def test_construct(self) -> None:
        justification = DecisionJustification(
            justification_id="just_1",
            supporting_policy=("policy_1",),
            supporting_assessment=("assessment_1",),
        )
        assert justification.supporting_policy == ("policy_1",)

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="justification_id is required"):
            DecisionJustification(justification_id="")

    def test_frozen(self) -> None:
        justification = DecisionJustification(justification_id="j1")
        with pytest.raises(AttributeError):
            justification.explanation = "x"  # type: ignore[misc]


class TestDecisionConfidence:
    def test_construct(self) -> None:
        confidence = DecisionConfidence(
            level=0.8,
            method="deterministic_factors",
            factors=("evidence",),
        )
        assert confidence.level == 0.8

    def test_rejects_level_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="level"):
            DecisionConfidence(level=1.5, method="m")

    def test_rejects_empty_method(self) -> None:
        with pytest.raises(ValueError, match="method is required"):
            DecisionConfidence(level=0.5, method="")

    def test_frozen(self) -> None:
        confidence = DecisionConfidence(level=0.5, method="m")
        with pytest.raises(AttributeError):
            confidence.level = 0.9  # type: ignore[misc]


class TestDecisionSummary:
    def test_defaults(self) -> None:
        summary = DecisionSummary()
        assert summary.confidence == 0.0
        assert summary.alternative_count == 0

    def test_rejects_confidence_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="confidence"):
            DecisionSummary(confidence=1.5)

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            DecisionSummary(evidence_count=-1)

    def test_frozen(self) -> None:
        summary = DecisionSummary()
        with pytest.raises(AttributeError):
            summary.confidence = 0.5  # type: ignore[misc]


class TestDecision:
    def test_construct(self) -> None:
        decision = Decision(
            decision_id="decision_abc",
            decision_type=DecisionType.SELECT_STRATEGY,
            choice=_choice(),
        )
        assert decision.decision_id == "decision_abc"
        assert decision.alternatives == ()
        assert decision.confidence is None

    def test_str(self) -> None:
        decision = Decision(
            decision_id="decision_abc",
            decision_type=DecisionType.SELECT_STRATEGY,
            choice=_choice(),
        )
        assert str(decision) == "decision_abc"

    def test_frozen(self) -> None:
        decision = Decision(
            decision_id="decision_abc",
            decision_type=DecisionType.SELECT_STRATEGY,
            choice=_choice(),
        )
        with pytest.raises(AttributeError):
            decision.decision_type = DecisionType.COMPLETE_STEP  # type: ignore[misc]
