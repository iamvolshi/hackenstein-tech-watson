"""Tests for reasoning models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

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


class TestReasoningConfidence:
    def test_construct(self) -> None:
        conf = ReasoningConfidence(
            level=0.85,
            method="manual",
            evidence_confidence=0.9,
            conclusion_confidence=0.8,
        )
        assert conf.level == 0.85
        assert conf.method == "manual"

    def test_rejects_level_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="level"):
            ReasoningConfidence(level=1.5, method="x", evidence_confidence=0.5, conclusion_confidence=0.5)

    def test_rejects_negative_weight(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            ReasoningConfidence(level=0.5, method="x", evidence_confidence=0.5, conclusion_confidence=0.5, weight=-1)

    def test_rejects_empty_method(self) -> None:
        with pytest.raises(ValueError, match="method"):
            ReasoningConfidence(level=0.5, method="", evidence_confidence=0.5, conclusion_confidence=0.5)

    def test_frozen(self) -> None:
        conf = ReasoningConfidence(level=0.5, method="x", evidence_confidence=0.5, conclusion_confidence=0.5)
        with pytest.raises(AttributeError):
            conf.level = 0.9  # type: ignore[misc]


class TestReasoningExplanation:
    def test_supporting_count(self) -> None:
        expl = ReasoningExplanation(
            supporting_evidence=("ev1", "ev2"),
            supporting_claims=("c1",),
            supporting_entities=("e1",),
        )
        assert expl.supporting_count() == 4

    def test_contradicting_count(self) -> None:
        expl = ReasoningExplanation(
            contradicting_evidence=("ev1",),
            contradicting_claims=("c1", "c2"),
        )
        assert expl.contradicting_count() == 3

    def test_frozen(self) -> None:
        expl = ReasoningExplanation(supporting_evidence=("ev1",))
        with pytest.raises(AttributeError):
            expl.supporting_evidence = ()  # type: ignore[misc]


class TestReasoningFinding:
    def test_construct(self) -> None:
        conf = ReasoningConfidence(level=0.7, method="manual", evidence_confidence=0.7, conclusion_confidence=0.7)
        expl = ReasoningExplanation(supporting_evidence=("ev1",))
        finding = ReasoningFinding(
            conclusion="Event occurred",
            category=FindingCategory.SUPPORTED,
            confidence=conf,
            explanation=expl,
        )
        assert finding.conclusion == "Event occurred"
        assert finding.category == FindingCategory.SUPPORTED

    def test_frozen(self) -> None:
        conf = ReasoningConfidence(level=0.7, method="manual", evidence_confidence=0.7, conclusion_confidence=0.7)
        expl = ReasoningExplanation(supporting_evidence=("ev1",))
        finding = ReasoningFinding(conclusion="x", category=FindingCategory.SUPPORTED, confidence=conf, explanation=expl)
        with pytest.raises(AttributeError):
            finding.conclusion = "y"  # type: ignore[misc]


class TestReasoningConflict:
    def test_construct(self) -> None:
        conflict = ReasoningConflict(
            kind=ConflictKind.CLAIM_CONFLICT,
            description="Two claims contradict",
        )
        assert conflict.kind == ConflictKind.CLAIM_CONFLICT


class TestReasoningGap:
    def test_construct(self) -> None:
        gap = ReasoningGap(
            kind=GapKind.MISSING_ENTITY,
            description="Entity not found",
        )
        assert gap.kind == GapKind.MISSING_ENTITY


class TestReasoningRecommendation:
    def test_construct(self) -> None:
        rec = ReasoningRecommendation(
            kind=RecommendationKind.COLLECT_EVIDENCE,
            description="Gather more evidence",
            priority=0.9,
        )
        assert rec.priority == 0.9

    def test_rejects_bad_priority(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            ReasoningRecommendation(
                kind=RecommendationKind.COLLECT_EVIDENCE,
                description="x",
                priority=1.5,
            )


class TestReasoningConclusion:
    def test_construct(self) -> None:
        conf = ReasoningConfidence(level=0.8, method="manual", evidence_confidence=0.8, conclusion_confidence=0.8)
        expl = ReasoningExplanation(supporting_evidence=("ev1",))
        finding = ReasoningFinding(conclusion="x", category=FindingCategory.SUPPORTED, confidence=conf, explanation=expl)
        conclusion = ReasoningConclusion(
            conclusion="Investigation points to X",
            confidence=conf,
            findings=(finding,),
        )
        assert len(conclusion.findings) == 1


class TestReasoningResult:
    def test_construct(self) -> None:
        result = ReasoningResult(
            reasoning_id="reasoning_abc123",
            investigation_id="my-inv",
            investigation_canonical_id="investigation_xyz",
        )
        assert result.reasoning_id == "reasoning_abc123"
        assert result.conclusions == ()
        assert result.overall_confidence is None  # no conclusions

    def test_frozen(self) -> None:
        result = ReasoningResult(
            reasoning_id="r1", investigation_id="i1", investigation_canonical_id="ic1"
        )
        with pytest.raises(AttributeError):
            result.reasoning_id = "r2"  # type: ignore[misc]
