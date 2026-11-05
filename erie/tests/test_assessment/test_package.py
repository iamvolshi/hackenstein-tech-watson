"""Tests for the assessment package — exports and integration."""

from __future__ import annotations

import erie.assessment as assessment_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(assessment_pkg, "AssessmentIdentity")
        assert hasattr(assessment_pkg, "canonical_assessment_id")
        assert hasattr(assessment_pkg, "assessment_identity")
        assert hasattr(assessment_pkg, "is_assessment_id")
        assert hasattr(assessment_pkg, "ASSESSMENT_PREFIX")
        assert hasattr(assessment_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(assessment_pkg, "Assessment")
        assert hasattr(assessment_pkg, "AssessmentScore")
        assert hasattr(assessment_pkg, "AssessmentDimension")
        assert hasattr(assessment_pkg, "AssessmentFinding")
        assert hasattr(assessment_pkg, "AssessmentRisk")
        assert hasattr(assessment_pkg, "AssessmentOpportunity")
        assert hasattr(assessment_pkg, "AssessmentSummary")
        assert hasattr(assessment_pkg, "AssessmentReadiness")
        assert hasattr(assessment_pkg, "AssessmentSeverity")
        assert hasattr(assessment_pkg, "RiskKind")
        assert hasattr(assessment_pkg, "OpportunityKind")
        assert hasattr(assessment_pkg, "FindingKind")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(assessment_pkg, "assess")
        assert hasattr(assessment_pkg, "calculate_scores")
        assert hasattr(assessment_pkg, "identify_risks")
        assert hasattr(assessment_pkg, "identify_opportunities")
        assert hasattr(assessment_pkg, "derive_findings")
        assert hasattr(assessment_pkg, "build_summary")
        assert hasattr(assessment_pkg, "create_identity")
        assert hasattr(assessment_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(assessment_pkg, "ValidationIssue")
        assert hasattr(assessment_pkg, "ValidationResult")
        assert hasattr(assessment_pkg, "validate_assessment")
        assert hasattr(assessment_pkg, "validate_assessment_identity")
        assert hasattr(assessment_pkg, "validate_assessment_score")

    def test_contract_exports(self) -> None:
        assert hasattr(assessment_pkg, "AssessmentEngine")
        assert hasattr(assessment_pkg, "AssessmentRepository")
        assert hasattr(assessment_pkg, "AssessmentValidator")
        assert hasattr(assessment_pkg, "AssessmentIdentityProvider")
        assert hasattr(assessment_pkg, "assess_investigation")
        assert hasattr(assessment_pkg, "get_assessment")
        assert hasattr(assessment_pkg, "upsert_assessment")

    def test_exception_exports(self) -> None:
        assert hasattr(assessment_pkg, "AssessmentError")
        assert hasattr(assessment_pkg, "AssessmentValidationError")
        assert hasattr(assessment_pkg, "AssessmentIdentityError")
        assert hasattr(assessment_pkg, "AssessmentEvaluationError")
        assert hasattr(assessment_pkg, "AssessmentCompositionError")
        assert hasattr(assessment_pkg, "AssessmentScoreError")
        assert hasattr(assessment_pkg, "AssessmentNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.assessment import (
            assess,
            derive_findings,
            identify_opportunities,
            identify_risks,
            validate,
        )
        from erie.assessment.models import AssessmentReadiness
        from erie.investigation import (
            attach_canon,
            attach_claim,
            attach_entity,
            attach_evidence,
            attach_relationship,
            create_investigation,
        )

        inv = create_investigation("integration-assessment")

        for i in range(4):
            inv = attach_evidence(inv, evidence_id=f"ev-{i}", description=f"evidence {i}")
        for i in range(2):
            inv = attach_claim(inv, claim_id=f"cl-{i}", description=f"claim {i}")
        inv = attach_entity(inv, entity_id="en-1", description="subject")
        inv = attach_relationship(inv, relationship_id="re-1", description="knows")
        inv = attach_canon(inv, event_id="ca-1", description="event")

        assessment = assess(inv)

        assert len(assessment.scores) == 8
        assert assessment.summary.overall_score > 0.0
        assert assessment.summary.readiness in (
            AssessmentReadiness.NOT_READY,
            AssessmentReadiness.DEVELOPING,
            AssessmentReadiness.READY,
        )
        assert derive_findings(inv)
        assert isinstance(identify_risks(inv), tuple)
        assert isinstance(identify_opportunities(inv), tuple)
        assert validate(assessment).valid

        # Assessment must not have mutated the investigation.
        assert len(inv.references) == 9
