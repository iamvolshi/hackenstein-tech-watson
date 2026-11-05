"""Tests for assessment lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.assessment import (
    assess,
    build_summary,
    calculate_scores,
    create_identity,
    derive_findings,
    identify_opportunities,
    identify_risks,
    validate,
)
from erie.assessment.exceptions import (
    AssessmentCompositionError,
    AssessmentIdentityError,
)
from erie.assessment.identity import assessment_identity
from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentIdentity,
    AssessmentReadiness,
    FindingKind,
    OpportunityKind,
    RiskKind,
)
from erie.assessment.validation import validate_assessment_identity
from erie.investigation import (
    attach_canon,
    attach_claim,
    attach_entity,
    attach_evidence,
    attach_relationship,
    create_investigation,
)
from erie.policy.models import PolicyDecision, PolicyResult
from erie.reasoning.models import (
    ConflictKind,
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningResult,
)


def _make_investigation(
    *,
    evidence: int = 0,
    claims: int = 0,
    entities: int = 0,
    relationships: int = 0,
    canon: int = 0,
) -> object:
    inv = create_investigation("case-lifecycle")
    for i in range(evidence):
        inv = attach_evidence(inv, evidence_id=f"ev-{i}", description=f"evidence {i}")
    for i in range(claims):
        inv = attach_claim(inv, claim_id=f"cl-{i}", description=f"claim {i}")
    for i in range(entities):
        inv = attach_entity(inv, entity_id=f"en-{i}", description=f"entity {i}")
    for i in range(relationships):
        inv = attach_relationship(inv, relationship_id=f"re-{i}", description=f"rel {i}")
    for i in range(canon):
        inv = attach_canon(inv, event_id=f"ca-{i}", description=f"canon {i}")
    return inv


def _reasoning_result(inv: object, *, level: float = 0.9) -> ReasoningResult:
    return ReasoningResult(
        reasoning_id="reasoning_test",
        investigation_id=inv.investigation_id,
        investigation_canonical_id=inv.canonical_id,
        overall_confidence=ReasoningConfidence(
            level=level,
            method="test",
            evidence_confidence=0.5,
            conclusion_confidence=level,
        ),
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        inv = _make_investigation()
        assert create_identity(inv) == create_identity(inv)

    def test_prefix(self) -> None:
        inv = _make_investigation()
        assert create_identity(inv).startswith("assessment_")

    def test_rejects_missing_canonical(self) -> None:
        class _Broken:
            canonical_id = ""

        with pytest.raises(AssessmentIdentityError, match="required"):
            create_identity(_Broken())  # type: ignore[arg-type]


class TestAssess:
    def test_composes_all_parts(self) -> None:
        inv = _make_investigation(evidence=3, claims=2, entities=2, relationships=1, canon=1)
        assessment = assess(inv)
        assert isinstance(assessment, Assessment)
        assert len(assessment.scores) == 8
        assert assessment.findings
        assert assessment.summary is not None

    def test_deterministic(self) -> None:
        inv = _make_investigation(evidence=2, claims=1)
        a1 = assess(inv)
        a2 = assess(inv)
        assert a1.assessment_id == a2.assessment_id
        assert a1.summary.overall_score == a2.summary.overall_score

    def test_does_not_mutate_investigation(self) -> None:
        inv = _make_investigation(evidence=1)
        references_before = len(inv.references)
        assess(inv)
        assert len(inv.references) == references_before

    def test_rejects_none(self) -> None:
        with pytest.raises(AssessmentCompositionError, match="None"):
            assess(None)  # type: ignore[arg-type]

    def test_rejects_invalid_investigation(self) -> None:
        class _Broken:
            canonical_id = ""

        with pytest.raises(AssessmentIdentityError):
            assess(_Broken())  # type: ignore[arg-type]

    def test_accepts_reasoning_input(self) -> None:
        inv = _make_investigation(evidence=2, claims=1)
        reasoning = _reasoning_result(inv, level=0.95)
        with_reasoning = assess(inv, reasoning=reasoning)
        without = assess(inv)
        assert with_reasoning.summary.overall_score != without.summary.overall_score

    def test_accepts_policy_input(self) -> None:
        inv = _make_investigation(evidence=2, claims=1)
        policy = PolicyResult(
            result_id="policy_test",
            target_id=inv.canonical_id,
            target_type="investigation",
            overall=PolicyDecision.FAIL,
        )
        assessment = assess(inv, policy=policy)
        assert any(
            risk.kind == RiskKind.UNSUPPORTED_CONCLUSIONS for risk in assessment.risks
        )


class TestSchemaVersionForwarding:
    def test_assess_validate_with_schema_version_2(self) -> None:
        inv = _make_investigation(evidence=2, claims=1)
        assessment_v2 = assess(inv, schema_version=2)
        assessment_v1 = assess(inv)
        assert assessment_v2.schema_version == 2
        assert assessment_v2.assessment_id != assessment_v1.assessment_id
        assert validate(assessment_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        inv = _make_investigation()
        identity = assessment_identity(inv, schema_version=2)  # type: ignore[arg-type]
        assert identity.schema_version == 2
        assert validate_assessment_identity(identity).valid


class TestCalculateScores:
    def test_one_score_per_dimension(self) -> None:
        inv = _make_investigation(evidence=3, claims=1)
        scores = calculate_scores(inv)
        assert len(scores) == len(AssessmentDimension)
        dims = {score.dimension for score in scores}
        assert dims == set(AssessmentDimension)

    def test_values_in_range(self) -> None:
        inv = _make_investigation(evidence=3, claims=1, entities=2, relationships=1, canon=1)
        for score in calculate_scores(inv):
            assert 0.0 <= score.value <= 1.0


class TestIdentifyRisks:
    def test_weak_chronology_on_empty(self) -> None:
        inv = _make_investigation()
        risks = identify_risks(inv)
        assert any(r.kind == RiskKind.WEAK_CHRONOLOGY for r in risks)

    def test_insufficient_evidence(self) -> None:
        inv = _make_investigation(claims=2)
        risks = identify_risks(inv)
        assert any(r.kind == RiskKind.INSUFFICIENT_EVIDENCE for r in risks)

    def test_unresolved_conflicts_from_reasoning(self) -> None:
        inv = _make_investigation(evidence=1)
        reasoning = _reasoning_result(inv)
        reasoning = ReasoningResult(
            reasoning_id=reasoning.reasoning_id,
            investigation_id=reasoning.investigation_id,
            investigation_canonical_id=reasoning.investigation_canonical_id,
            overall_confidence=reasoning.overall_confidence,
            conflicts=(
                ReasoningConflict(
                    kind=ConflictKind.CLAIM_CONFLICT, description="clash"
                ),
            ),
        )
        risks = identify_risks(inv, reasoning=reasoning)
        assert any(r.kind == RiskKind.UNRESOLVED_CONFLICTS for r in risks)

    def test_orphan_entities(self) -> None:
        inv = _make_investigation(entities=3)
        risks = identify_risks(inv)
        assert any(r.kind == RiskKind.ORPHAN_ENTITIES for r in risks)


class TestIdentifyOpportunities:
    def test_empty_investigation(self) -> None:
        inv = _make_investigation()
        opportunities = identify_opportunities(inv)
        assert any(o.kind == OpportunityKind.IMPROVE_CHRONOLOGY for o in opportunities)

    def test_corroborate_evidence(self) -> None:
        inv = _make_investigation(claims=3, evidence=1)
        opportunities = identify_opportunities(inv)
        assert any(
            o.kind == OpportunityKind.CORROBORATE_EVIDENCE for o in opportunities
        )

    def test_identify_missing_entities(self) -> None:
        inv = _make_investigation(claims=1, evidence=1)
        opportunities = identify_opportunities(inv)
        assert any(
            o.kind == OpportunityKind.IDENTIFY_MISSING_ENTITIES for o in opportunities
        )


class TestDeriveFindings:
    def test_eight_findings(self) -> None:
        inv = _make_investigation(evidence=3, claims=1)
        findings = derive_findings(inv)
        assert len(findings) == 8

    def test_finding_kinds(self) -> None:
        inv = _make_investigation(
            evidence=10, claims=2, entities=3, relationships=3, canon=2
        )
        findings = derive_findings(inv)
        kinds = {f.kind for f in findings}
        assert FindingKind.STRENGTH in kinds

    def test_deterministic_ids(self) -> None:
        inv = _make_investigation(evidence=2, claims=1)
        f1 = derive_findings(inv)
        f2 = derive_findings(inv)
        assert [f.finding_id for f in f1] == [f.finding_id for f in f2]


class TestBuildSummary:
    def test_ready_readiness(self) -> None:
        inv = _make_investigation(
            evidence=10, claims=2, entities=4, relationships=6, canon=4
        )
        scores = calculate_scores(inv)
        summary = build_summary(scores)
        assert summary.readiness == AssessmentReadiness.READY
        assert summary.overall_score >= 0.7

    def test_not_ready_readiness(self) -> None:
        inv = _make_investigation()
        scores = calculate_scores(inv)
        summary = build_summary(scores)
        assert summary.readiness == AssessmentReadiness.NOT_READY
        assert summary.overall_score < 0.4

    def test_strengths_and_weaknesses(self) -> None:
        inv = _make_investigation(
            evidence=10, claims=2, entities=4, relationships=6, canon=4
        )
        scores = calculate_scores(inv)
        summary = build_summary(scores)
        assert summary.strengths
        # Evidence coverage is 10/26 ≈ 0.385, below the 0.4 weakness threshold.
        assert "evidence_coverage" in summary.weaknesses

    def test_empty_scores(self) -> None:
        summary = build_summary(())
        assert summary.overall_score == 0.0
        assert summary.readiness == AssessmentReadiness.NOT_READY


class TestValidateWrapper:
    def test_assessment(self) -> None:
        inv = _make_investigation(evidence=1)
        assert validate(assess(inv)).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        inv = _make_investigation()
        identity = AssessmentIdentity(
            assessment_id=create_identity(inv),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        assert validate(identity).valid

    def test_scores(self) -> None:
        inv = _make_investigation(evidence=1)
        for score in calculate_scores(inv):
            assert validate(score).valid
