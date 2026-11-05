"""Tests for reasoning validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.investigation.identity import canonical_investigation_id
from erie.investigation.models import Investigation
from erie.reasoning.identity import canonical_reasoning_id
from erie.reasoning.models import (
    ConflictKind,
    FindingCategory,
    GapKind,
    ReasoningConclusion,
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningExplanation,
    ReasoningFinding,
    ReasoningGap,
    ReasoningRecommendation,
    ReasoningResult,
    RecommendationKind,
)
from erie.reasoning.validation import (
    ValidationIssue,
    ValidationResult,
    validate_investigation_input,
    validate_reasoning_conclusion,
    validate_reasoning_confidence,
    validate_reasoning_conflict,
    validate_reasoning_finding,
    validate_reasoning_gap,
    validate_reasoning_recommendation,
    validate_reasoning_result,
)


def _make_confidence(level: float = 0.8) -> ReasoningConfidence:
    return ReasoningConfidence(
        level=level, method="manual", evidence_confidence=level, conclusion_confidence=level
    )


def _make_finding(conclusion: str = "Event occurred") -> ReasoningFinding:
    return ReasoningFinding(
        conclusion=conclusion,
        category=FindingCategory.SUPPORTED,
        confidence=_make_confidence(),
        explanation=ReasoningExplanation(supporting_evidence=("ev1",)),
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


class TestValidateConfidence:
    def test_valid(self) -> None:
        conf = _make_confidence()
        assert validate_reasoning_confidence(conf).valid

    def test_null(self) -> None:
        result = validate_reasoning_confidence(None)
        assert not result.valid


class TestValidateExplanation:
    def test_valid_with_supporting(self) -> None:
        from erie.reasoning.validation import validate_reasoning_explanation

        expl = ReasoningExplanation(supporting_evidence=("ev1",))
        assert validate_reasoning_explanation(expl).valid

    def test_empty_fails(self) -> None:
        from erie.reasoning.validation import validate_reasoning_explanation

        expl = ReasoningExplanation()
        result = validate_reasoning_explanation(expl)
        assert not result.valid
        assert any(i.code == "empty_explanation" for i in result.issues)


class TestValidateFinding:
    def test_valid(self) -> None:
        finding = _make_finding()
        assert validate_reasoning_finding(finding).valid

    def test_null(self) -> None:
        result = validate_reasoning_finding(None)
        assert not result.valid

    def test_empty_conclusion(self) -> None:
        finding = ReasoningFinding(
            conclusion="",
            category=FindingCategory.SUPPORTED,
            confidence=_make_confidence(),
            explanation=ReasoningExplanation(supporting_evidence=("ev1",)),
        )
        result = validate_reasoning_finding(finding)
        assert not result.valid


class TestValidateConflict:
    def test_valid(self) -> None:
        conflict = ReasoningConflict(
            kind=ConflictKind.CLAIM_CONFLICT,
            description="test",
        )
        assert validate_reasoning_conflict(conflict).valid

    def test_empty_description(self) -> None:
        conflict = ReasoningConflict(kind=ConflictKind.CLAIM_CONFLICT, description="")
        result = validate_reasoning_conflict(conflict)
        assert not result.valid


class TestValidateGap:
    def test_valid(self) -> None:
        gap = ReasoningGap(
            kind=GapKind.MISSING_ENTITY,
            description="test",
        )
        assert validate_reasoning_gap(gap).valid

    def test_empty_description(self) -> None:
        gap = ReasoningGap(kind=GapKind.MISSING_ENTITY, description="")
        result = validate_reasoning_gap(gap)
        assert not result.valid


class TestValidateRecommendation:
    def test_valid(self) -> None:
        rec = ReasoningRecommendation(
            kind=RecommendationKind.COLLECT_EVIDENCE,
            description="test",
            priority=0.8,
        )
        assert validate_reasoning_recommendation(rec).valid

    def test_bad_priority(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            ReasoningRecommendation(
                kind=RecommendationKind.COLLECT_EVIDENCE,
                description="test",
                priority=2.0,
            )


class TestValidateConclusion:
    def test_valid(self) -> None:
        conclusion = ReasoningConclusion(
            conclusion="Test conclusion",
            confidence=_make_confidence(),
            findings=(_make_finding(),),
        )
        assert validate_reasoning_conclusion(conclusion).valid


class TestValidateReasoningResult:
    def test_valid(self) -> None:
        inv = Investigation(
            investigation_id="test-inv",
            canonical_id=canonical_investigation_id("test-inv"),
        )
        result = ReasoningResult(
            reasoning_id=canonical_reasoning_id(inv.canonical_id),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        assert validate_reasoning_result(result).valid

    def test_invalid_reasoning_id(self) -> None:
        result = ReasoningResult(
            reasoning_id="bad_id",
            investigation_id="inv",
            investigation_canonical_id="investigation_xyz",
        )
        val = validate_reasoning_result(result)
        assert not val.valid
        assert any(i.code == "invalid_reasoning_id" for i in val.issues)

    def test_canonical_id_mismatch(self) -> None:
        result = ReasoningResult(
            reasoning_id=canonical_reasoning_id("investigation_abc"),
            investigation_id="inv",
            investigation_canonical_id="investigation_xyz",
        )
        val = validate_reasoning_result(result)
        assert not val.valid
        assert any(i.code == "reasoning_id_mismatch" for i in val.issues)


class TestValidateInvestigationInput:
    def test_valid(self) -> None:
        inv = Investigation(
            investigation_id="test-inv",
            canonical_id=canonical_investigation_id("test-inv"),
        )
        assert validate_investigation_input(inv).valid

    def test_none(self) -> None:
        result = validate_investigation_input(None)
        assert not result.valid
