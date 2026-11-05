"""Tests for reasoning package — exports and integration."""

from __future__ import annotations

import erie.reasoning as reasoning_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(reasoning_pkg, "canonical_reasoning_id")
        assert hasattr(reasoning_pkg, "reasoning_identity")
        assert hasattr(reasoning_pkg, "is_reasoning_id")
        assert hasattr(reasoning_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(reasoning_pkg, "ReasoningResult")
        assert hasattr(reasoning_pkg, "ReasoningConclusion")
        assert hasattr(reasoning_pkg, "ReasoningFinding")
        assert hasattr(reasoning_pkg, "ReasoningConflict")
        assert hasattr(reasoning_pkg, "ReasoningGap")
        assert hasattr(reasoning_pkg, "ReasoningRecommendation")
        assert hasattr(reasoning_pkg, "ReasoningConfidence")
        assert hasattr(reasoning_pkg, "ReasoningExplanation")
        assert hasattr(reasoning_pkg, "FindingCategory")
        assert hasattr(reasoning_pkg, "ConflictKind")
        assert hasattr(reasoning_pkg, "GapKind")
        assert hasattr(reasoning_pkg, "RecommendationKind")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(reasoning_pkg, "evaluate")
        assert hasattr(reasoning_pkg, "create_identity")
        assert hasattr(reasoning_pkg, "add_conclusion")
        assert hasattr(reasoning_pkg, "add_finding")
        assert hasattr(reasoning_pkg, "add_conflict")
        assert hasattr(reasoning_pkg, "add_gap")
        assert hasattr(reasoning_pkg, "add_recommendation")
        assert hasattr(reasoning_pkg, "update_overall_confidence")
        assert hasattr(reasoning_pkg, "calculate_confidence")
        assert hasattr(reasoning_pkg, "derive_findings")
        assert hasattr(reasoning_pkg, "derive_conflicts")
        assert hasattr(reasoning_pkg, "derive_gaps")
        assert hasattr(reasoning_pkg, "derive_recommendations")
        assert hasattr(reasoning_pkg, "validate")

    def test_contract_exports(self) -> None:
        assert hasattr(reasoning_pkg, "ReasoningEngine")
        assert hasattr(reasoning_pkg, "ReasoningValidator")
        assert hasattr(reasoning_pkg, "ReasoningIdentityProvider")
        assert hasattr(reasoning_pkg, "evaluate_investigation")

    def test_exception_exports(self) -> None:
        assert hasattr(reasoning_pkg, "ReasoningError")
        assert hasattr(reasoning_pkg, "ReasoningValidationError")
        assert hasattr(reasoning_pkg, "ReasoningIdentityError")
        assert hasattr(reasoning_pkg, "ReasoningCompositionError")


class TestIntegration:
    def test_full_evaluation(self) -> None:
        from erie.investigation.identity import canonical_investigation_id
        from erie.investigation.models import Investigation
        from erie.reasoning.models import (
            FindingCategory,
            GapKind,
            ReasoningConclusion,
            ReasoningConfidence,
            ReasoningExplanation,
            ReasoningFinding,
        )

        inv = Investigation(
            investigation_id="integration-test",
            canonical_id=canonical_investigation_id("integration-test"),
        )

        conf = ReasoningConfidence(
            level=0.85, method="manual", evidence_confidence=0.85, conclusion_confidence=0.85
        )
        finding = ReasoningFinding(
            conclusion="Event X occurred",
            category=FindingCategory.SUPPORTED,
            confidence=conf,
            explanation=ReasoningExplanation(supporting_evidence=("ev1", "ev2")),
        )
        conclusion = ReasoningConclusion(
            conclusion="Investigation points to Event X",
            confidence=conf,
            findings=(finding,),
        )

        result = reasoning_pkg.evaluate(
            inv,
            findings=(finding,),
            conclusions=(conclusion,),
        )

        assert result.reasoning_id.startswith("reasoning_")
        assert result.investigation_id == "integration-test"
        assert len(result.findings) == 1
        assert len(result.conclusions) == 1
        assert result.overall_confidence is not None
        assert result.overall_confidence.level > 0.0

        # Validate the result.
        check = reasoning_pkg.validate(result)
        assert check.valid

        # Add more via lifecycle.
        result2 = reasoning_pkg.add_conclusion(result, conclusion)
        assert len(result2.conclusions) == 1  # replaced

        # Add a gap.
        from erie.reasoning.models import ReasoningGap

        gap = ReasoningGap(
            kind=GapKind.MISSING_ENTITY,
            description="Missing Person entity",
        )
        result3 = reasoning_pkg.add_gap(result, gap)
        assert len(result3.gaps) == 1
