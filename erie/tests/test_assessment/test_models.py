"""Tests for assessment models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.assessment.models import (
    Assessment,
    AssessmentDimension,
    AssessmentFinding,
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


class TestAssessmentDimension:
    def test_members(self) -> None:
        expected = {
            "evidence_quality",
            "evidence_coverage",
            "claim_support",
            "entity_resolution",
            "relationship_integrity",
            "canon_completeness",
            "investigation_completeness",
            "reasoning_quality",
        }
        assert {d.value for d in AssessmentDimension} == expected


class TestAssessmentScore:
    def test_construct(self) -> None:
        score = AssessmentScore(
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            value=0.8,
            weight=1.0,
            basis=("evidence_count",),
        )
        assert score.dimension == AssessmentDimension.EVIDENCE_QUALITY
        assert score.value == 0.8

    def test_rejects_value_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            AssessmentScore(dimension=AssessmentDimension.CLAIM_SUPPORT, value=1.5)
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            AssessmentScore(dimension=AssessmentDimension.CLAIM_SUPPORT, value=-0.1)

    def test_rejects_nonpositive_weight(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            AssessmentScore(dimension=AssessmentDimension.CLAIM_SUPPORT, value=0.5, weight=0.0)

    def test_rejects_invalid_dimension(self) -> None:
        with pytest.raises(ValueError, match="dimension"):
            AssessmentScore(dimension="bogus", value=0.5)  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        score = AssessmentScore(dimension=AssessmentDimension.CLAIM_SUPPORT, value=0.5)
        with pytest.raises(AttributeError):
            score.value = 0.9  # type: ignore[misc]


class TestAssessmentFinding:
    def test_construct(self) -> None:
        finding = AssessmentFinding(
            finding_id="finding_1",
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            kind=FindingKind.WEAKNESS,
            description="low evidence",
            severity=AssessmentSeverity.HIGH,
        )
        assert finding.finding_id == "finding_1"
        assert finding.kind == FindingKind.WEAKNESS

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="finding_id is required"):
            AssessmentFinding(
                finding_id="",
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                kind=FindingKind.NOTE,
                description="x",
            )

    def test_rejects_empty_description(self) -> None:
        with pytest.raises(ValueError, match="description is required"):
            AssessmentFinding(
                finding_id="f1",
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                kind=FindingKind.NOTE,
                description="",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            AssessmentFinding(
                finding_id="f1",
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                kind="bogus",  # type: ignore[arg-type]
                description="x",
            )

    def test_frozen(self) -> None:
        finding = AssessmentFinding(
            finding_id="f1",
            dimension=AssessmentDimension.CLAIM_SUPPORT,
            kind=FindingKind.NOTE,
            description="x",
        )
        with pytest.raises(AttributeError):
            finding.kind = FindingKind.STRENGTH  # type: ignore[misc]


class TestAssessmentRisk:
    def test_construct(self) -> None:
        risk = AssessmentRisk(
            risk_id="risk_1",
            kind=RiskKind.INSUFFICIENT_EVIDENCE,
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            severity=AssessmentSeverity.HIGH,
            description="not enough evidence",
        )
        assert risk.kind == RiskKind.INSUFFICIENT_EVIDENCE
        assert risk.severity == AssessmentSeverity.HIGH

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="risk_id is required"):
            AssessmentRisk(
                risk_id="",
                kind=RiskKind.LOW_CONFIDENCE,
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                severity=AssessmentSeverity.MEDIUM,
                description="x",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            AssessmentRisk(
                risk_id="r1",
                kind="bogus",  # type: ignore[arg-type]
                dimension=AssessmentDimension.CLAIM_SUPPORT,
                severity=AssessmentSeverity.MEDIUM,
                description="x",
            )

    def test_frozen(self) -> None:
        risk = AssessmentRisk(
            risk_id="r1",
            kind=RiskKind.LOW_CONFIDENCE,
            dimension=AssessmentDimension.CLAIM_SUPPORT,
            severity=AssessmentSeverity.MEDIUM,
            description="x",
        )
        with pytest.raises(AttributeError):
            risk.severity = AssessmentSeverity.LOW  # type: ignore[misc]


class TestAssessmentOpportunity:
    def test_construct(self) -> None:
        opp = AssessmentOpportunity(
            opportunity_id="opp_1",
            kind=OpportunityKind.CORROBORATE_EVIDENCE,
            dimension=AssessmentDimension.EVIDENCE_QUALITY,
            description="collect more",
            potential=0.6,
        )
        assert opp.kind == OpportunityKind.CORROBORATE_EVIDENCE
        assert opp.potential == 0.6

    def test_rejects_potential_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="potential"):
            AssessmentOpportunity(
                opportunity_id="o1",
                kind=OpportunityKind.RESOLVE_CONFLICTS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                description="x",
                potential=1.5,
            )

    def test_rejects_empty_description(self) -> None:
        with pytest.raises(ValueError, match="description is required"):
            AssessmentOpportunity(
                opportunity_id="o1",
                kind=OpportunityKind.RESOLVE_CONFLICTS,
                dimension=AssessmentDimension.REASONING_QUALITY,
                description="",
            )

    def test_frozen(self) -> None:
        opp = AssessmentOpportunity(
            opportunity_id="o1",
            kind=OpportunityKind.RESOLVE_CONFLICTS,
            dimension=AssessmentDimension.REASONING_QUALITY,
            description="x",
        )
        with pytest.raises(AttributeError):
            opp.potential = 0.9  # type: ignore[misc]


class TestAssessmentSummary:
    def test_defaults(self) -> None:
        summary = AssessmentSummary()
        assert summary.overall_score == 0.0
        assert summary.readiness == AssessmentReadiness.NOT_READY
        assert summary.confidence == 0.0

    def test_rejects_score_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="overall_score"):
            AssessmentSummary(overall_score=1.5)

    def test_rejects_confidence_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="confidence"):
            AssessmentSummary(confidence=-0.1)

    def test_frozen(self) -> None:
        summary = AssessmentSummary(overall_score=0.5)
        with pytest.raises(AttributeError):
            summary.overall_score = 0.9  # type: ignore[misc]


class TestAssessment:
    def test_construct(self) -> None:
        assessment = Assessment(
            assessment_id="assessment_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert assessment.assessment_id == "assessment_abc"
        assert assessment.investigation_id == "case-1"

    def test_defaults(self) -> None:
        assessment = Assessment(
            assessment_id="assessment_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert assessment.scores == ()
        assert assessment.risks == ()
        assert assessment.opportunities == ()

    def test_frozen(self) -> None:
        assessment = Assessment(
            assessment_id="assessment_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            assessment.investigation_id = "case-2"  # type: ignore[misc]

    def test_str(self) -> None:
        assessment = Assessment(
            assessment_id="assessment_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert str(assessment) == "assessment_abc"
