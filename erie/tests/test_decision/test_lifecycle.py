"""Tests for decision lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.decision import (
    add_alternative,
    attach_evidence,
    attach_justification,
    create_decision,
    create_identity,
    derive_confidence,
    derive_summary,
    set_confidence,
    validate,
)
from erie.decision.exceptions import (
    DecisionCompositionError,
    DecisionIdentityError,
)
from erie.decision.identity import decision_identity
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
from erie.decision.validation import validate_decision_identity


def _choice(reference: str = "strategy_1") -> DecisionChoice:
    return DecisionChoice(
        choice_id="choice_1",
        decision_type=DecisionType.SELECT_STRATEGY,
        selected_reference=reference,
        rationale="Highest score.",
    )


def _evidence(evidence_id: str = "ev_1") -> DecisionEvidence:
    return DecisionEvidence(
        evidence_id=evidence_id,
        reference="strategy_1",
        source=DecisionEvidenceSource.STRATEGY,
    )


def _justification() -> DecisionJustification:
    return DecisionJustification(
        justification_id="just_1",
        supporting_policy=("policy_1",),
        explanation="Policy compliance.",
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity(
            DecisionType.SELECT_STRATEGY, "strategy_1"
        ) == create_identity(DecisionType.SELECT_STRATEGY, "strategy_1")

    def test_prefix(self) -> None:
        assert create_identity(DecisionType.SELECT_STRATEGY, "s1").startswith("decision_")

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(DecisionIdentityError, match="required"):
            create_identity(DecisionType.SELECT_STRATEGY, "")


class TestCreateDecision:
    def test_composes_choice(self) -> None:
        decision = create_decision(_choice())
        assert isinstance(decision, Decision)
        assert decision.decision_type == DecisionType.SELECT_STRATEGY
        assert decision.choice.selected_reference == "strategy_1"

    def test_deterministic(self) -> None:
        d1 = create_decision(_choice())
        d2 = create_decision(_choice())
        assert d1.decision_id == d2.decision_id

    def test_derives_confidence(self) -> None:
        decision = create_decision(_choice())
        assert decision.confidence is not None
        assert decision.confidence.level == 0.5

    def test_derived_confidence_reflects_evidence(self) -> None:
        decision = create_decision(_choice())
        decision = attach_evidence(decision, _evidence())
        assert decision.confidence is not None
        assert decision.confidence.level == 0.6
        assert "evidence" in decision.confidence.factors

    def test_accepts_explicit_confidence(self) -> None:
        confidence = DecisionConfidence(level=0.9, method="manual")
        decision = create_decision(_choice(), confidence=confidence)
        assert decision.confidence.level == 0.9
        assert decision.confidence.method == "manual"

    def test_rejects_none_choice(self) -> None:
        with pytest.raises(DecisionCompositionError, match="choice"):
            create_decision(None)  # type: ignore[arg-type]

    def test_summary_derived(self) -> None:
        decision = create_decision(_choice())
        assert decision.summary.decision_type == DecisionType.SELECT_STRATEGY
        assert decision.summary.selected_reference == "strategy_1"


class TestSchemaVersionForwarding:
    def test_create_decision_validate_with_schema_version_2(self) -> None:
        decision_v2 = create_decision(_choice(), schema_version=2)
        decision_v1 = create_decision(_choice())
        assert decision_v2.schema_version == 2
        assert decision_v2.decision_id != decision_v1.decision_id
        assert validate(decision_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        identity = decision_identity(
            DecisionType.SELECT_STRATEGY, "strategy_1", schema_version=2
        )
        assert identity.schema_version == 2
        assert validate_decision_identity(identity).valid


class TestAddAlternative:
    def test_adds_alternative(self) -> None:
        decision = create_decision(_choice())
        updated = add_alternative(
            decision,
            DecisionAlternative(
                alternative_id="alt_1",
                reference="candidate_a",
                reason_not_selected="Lower score.",
            ),
        )
        assert len(updated.alternatives) == 1
        assert updated.summary.alternative_count == 1

    def test_replaces_existing(self) -> None:
        decision = create_decision(_choice())
        alt = DecisionAlternative(
            alternative_id="alt_1",
            reference="candidate_a",
            reason_not_selected="Lower score.",
        )
        decision = add_alternative(decision, alt)
        updated = add_alternative(
            decision,
            DecisionAlternative(
                alternative_id="alt_1",
                reference="candidate_b",
                reason_not_selected="Changed.",
            ),
        )
        assert len(updated.alternatives) == 1
        assert updated.alternatives[0].reference == "candidate_b"

    def test_immutable(self) -> None:
        decision = create_decision(_choice())
        add_alternative(
            decision,
            DecisionAlternative(
                alternative_id="alt_1",
                reference="candidate_a",
                reason_not_selected="x",
            ),
        )
        assert len(decision.alternatives) == 0


class TestAttachEvidence:
    def test_attaches_evidence(self) -> None:
        decision = create_decision(_choice())
        updated = attach_evidence(decision, _evidence())
        assert len(updated.evidence) == 1
        assert updated.summary.evidence_count == 1

    def test_deduplicates_by_id(self) -> None:
        decision = create_decision(_choice())
        decision = attach_evidence(decision, _evidence("ev_1"))
        updated = attach_evidence(decision, _evidence("ev_1"))
        assert len(updated.evidence) == 1

    def test_immutable(self) -> None:
        decision = create_decision(_choice())
        attach_evidence(decision, _evidence())
        assert len(decision.evidence) == 0


class TestAttachJustification:
    def test_attaches_justification(self) -> None:
        decision = create_decision(_choice())
        updated = attach_justification(decision, _justification())
        assert updated.justification is not None
        assert updated.justification.supporting_policy == ("policy_1",)

    def test_recomputes_derived_confidence(self) -> None:
        decision = create_decision(_choice())
        updated = attach_justification(decision, _justification())
        assert updated.confidence is not None
        assert updated.confidence.level == 0.6
        assert "policy" in updated.confidence.factors


class TestSetConfidence:
    def test_sets_confidence(self) -> None:
        decision = create_decision(_choice())
        confidence = DecisionConfidence(level=0.85, method="expert")
        updated = set_confidence(decision, confidence)
        assert updated.confidence.level == 0.85
        assert updated.confidence.method == "expert"
        assert updated.summary.confidence == 0.85

    def test_custom_confidence_preserved_on_attach(self) -> None:
        decision = create_decision(_choice())
        decision = set_confidence(
            decision, DecisionConfidence(level=0.85, method="expert")
        )
        updated = attach_evidence(decision, _evidence())
        assert updated.confidence.level == 0.85
        assert updated.confidence.method == "expert"


class TestDeriveConfidence:
    def test_full_factors(self) -> None:
        decision = create_decision(_choice())
        decision = attach_evidence(decision, _evidence())
        decision = attach_justification(
            decision,
            DecisionJustification(
                justification_id="j1",
                supporting_policy=("p1",),
                supporting_reasoning=("r1",),
                supporting_assessment=("a1",),
                supporting_strategy=("s1",),
            ),
        )
        confidence = derive_confidence(decision)
        assert confidence.level == 1.0
        assert "policy" in confidence.factors
        assert "reasoning" in confidence.factors
        assert "assessment" in confidence.factors
        assert "strategy" in confidence.factors
        assert "evidence" in confidence.factors

    def test_rejects_none(self) -> None:
        with pytest.raises(DecisionCompositionError, match="None"):
            derive_confidence(None)  # type: ignore[arg-type]


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        decision = create_decision(_choice())
        decision = add_alternative(
            decision,
            DecisionAlternative(
                alternative_id="a1",
                reference="candidate_a",
                reason_not_selected="x",
            ),
        )
        decision = attach_evidence(decision, _evidence())
        summary = derive_summary(decision)
        assert isinstance(summary, DecisionSummary)
        assert summary.alternative_count == 1
        assert summary.evidence_count == 1
        assert summary.decision_type == DecisionType.SELECT_STRATEGY

    def test_rejects_none(self) -> None:
        with pytest.raises(DecisionCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_decision(self) -> None:
        assert validate(create_decision(_choice())).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = DecisionIdentity(
            decision_id=create_identity(
                DecisionType.SELECT_STRATEGY, "strategy_1"
            ),
            decision_type=DecisionType.SELECT_STRATEGY,
            selected_reference="strategy_1",
        )
        assert validate(identity).valid

    def test_choice(self) -> None:
        assert validate(_choice()).valid

    def test_evidence(self) -> None:
        assert validate(_evidence()).valid
