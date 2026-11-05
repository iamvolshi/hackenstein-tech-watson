"""Tests for assessment validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.assessment.identity import canonical_assessment_id
from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentFinding,
    AssessmentIdentity,
    AssessmentOpportunity,
    AssessmentReadiness,
    AssessmentRisk,
    AssessmentScore,
    AssessmentSeverity,
    AssessmentSummary,
    FindingKind,
    OpportunityKind,
    RiskKind,
)
from erie.assessment.validation import (
    ValidationIssue,
    ValidationResult,
    validate_assessment,
    validate_assessment_finding,
    validate_assessment_identity,
    validate_assessment_opportunity,
    validate_assessment_risk,
    validate_assessment_score,
    validate_assessment_summary,
)
from erie.investigation import create_investigation


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


def _identity(assessment_id: str, investigation_canonical_id: str) -> AssessmentIdentity:
    return AssessmentIdentity(
        assessment_id=assessment_id,
        investigation_id="case-1",
        investigation_canonical_id=investigation_canonical_id,
    )


class TestValidateIdentity:
    def test_valid(self) -> None:
        cid = canonical_assessment_id("investigation_abc")
        result = validate_assessment_identity(_identity(cid, "investigation_abc"))
        assert result.valid

    def test_null(self) -> None:
        result = validate_assessment_identity(None)
        assert not result.valid

    def test_wrong_assessment_id(self) -> None:
        result = validate_assessment_identity(
            _identity("assessment_wrong", "investigation_abc")
        )
        assert not result.valid
        assert any(i.code == "assessment_id_mismatch" for i in result.issues)


class TestValidateScore:
    def test_valid(self) -> None:
        score = AssessmentScore(
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            value=0.8,
            weight=1.0,
        )
        assert validate_assessment_score(score).valid

    def test_null(self) -> None:
        assert not validate_assessment_score(None).valid

    def test_value_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            AssessmentScore(dimension=AssessmentDimension.CLAIM_SUPPORT, value=1.2)


class TestValidateFinding:
    def test_valid(self) -> None:
        finding = AssessmentFinding(
            finding_id="f1",
            dimension=AssessmentDimension.CLAIM_SUPPORT,
            kind=FindingKind.STRENGTH,
            description="strong",
        )
        assert validate_assessment_finding(finding).valid

    def test_null(self) -> None:
        assert not validate_assessment_finding(None).valid

    def test_empty_description_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="description is required"):
            AssessmentFinding(
                finding_id="f1",
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                kind=FindingKind.NOTE,
                description="",
            )


class TestValidateRisk:
    def test_valid(self) -> None:
        risk = AssessmentRisk(
            risk_id="r1",
            kind=RiskKind.LOW_CONFIDENCE,
            dimension=AssessmentDimension.CLAIM_SUPPORT,
            severity=AssessmentSeverity.MEDIUM,
            description="low",
        )
        assert validate_assessment_risk(risk).valid

    def test_null(self) -> None:
        assert not validate_assessment_risk(None).valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="risk_id is required"):
            AssessmentRisk(
                risk_id="",
                kind=RiskKind.LOW_CONFIDENCE,
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                severity=AssessmentSeverity.MEDIUM,
                description="x",
            )


class TestValidateOpportunity:
    def test_valid(self) -> None:
        opp = AssessmentOpportunity(
            opportunity_id="o1",
            kind=OpportunityKind.RESOLVE_CONFLICTS,
            dimension=AssessmentDimension.REASONING_QUALITY,
            description="resolve",
        )
        assert validate_assessment_opportunity(opp).valid

    def test_null(self) -> None:
        assert not validate_assessment_opportunity(None).valid

    def test_bad_potential_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="potential"):
            AssessmentOpportunity(
                opportunity_id="o1",
                kind=OpportunityKind.RESOLVE_CONFLICTS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                description="x",
                potential=2.0,
            )


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = AssessmentSummary(
            overall_score=0.6,
            readiness=AssessmentReadiness.DEVELOPING,
            confidence=0.7,
            strengths=("evidence_quality",),
        )
        assert validate_assessment_summary(summary).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="overall_score"):
            AssessmentSummary(overall_score=3.0)


class TestValidateAssessment:
    def test_valid_assessed(self) -> None:
        from erie.assessment import assess

        inv = create_investigation("case-valid")
        assessment = assess(inv)
        assert validate_assessment(assessment).valid

    def test_null(self) -> None:
        assert not validate_assessment(None).valid

    def test_mismatched_id(self) -> None:
        inv = create_investigation("case-mismatch")
        assessment = Assessment(
            assessment_id="assessment_wrong",
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        result = validate_assessment(assessment)
        assert not result.valid
        assert any(i.code == "assessment_id_mismatch" for i in result.issues)

    def test_duplicate_dimension_scores(self) -> None:
        inv = create_investigation("case-dupe")
        cid = canonical_assessment_id(inv.canonical_id)
        score = AssessmentScore(
            dimension=AssessmentDimension.CLAIM_SUPPORT, value=0.5
        )
        assessment = Assessment(
            assessment_id=cid,
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
            scores=(score, score),
        )
        result = validate_assessment(assessment)
        assert not result.valid
        assert any(i.code == "duplicate_dimension" for i in result.issues)
