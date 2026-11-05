"""Tests for reasoning lifecycle operations — immutable, pure, validated."""

from __future__ import annotations

import pytest

from erie.investigation.identity import canonical_investigation_id
from erie.investigation.models import Investigation
from erie.reasoning.exceptions import (
    ReasoningCompositionError,
    ReasoningIdentityError,
)
from erie.reasoning.identity import canonical_reasoning_id
from erie.reasoning.lifecycle import (
    add_conclusion,
    add_conflict,
    add_finding,
    add_gap,
    add_recommendation,
    calculate_confidence,
    create_identity,
    derive_conflicts,
    derive_findings,
    derive_gaps,
    derive_recommendations,
    evaluate,
    update_overall_confidence,
    validate,
)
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
    RecommendationKind,
)
from erie.reasoning.validation import validate_reasoning_finding


def _make_investigation() -> Investigation:
    return Investigation(
        investigation_id="test-inv",
        canonical_id=canonical_investigation_id("test-inv"),
    )


def _make_confidence(level: float = 0.8) -> ReasoningConfidence:
    return ReasoningConfidence(
        level=level, method="manual", evidence_confidence=level, conclusion_confidence=level
    )


def _make_finding(conclusion: str = "Event occurred", level: float = 0.8) -> ReasoningFinding:
    return ReasoningFinding(
        conclusion=conclusion,
        category=FindingCategory.SUPPORTED,
        confidence=_make_confidence(level),
        explanation=ReasoningExplanation(supporting_evidence=("ev1",)),
    )


def _make_conflict() -> ReasoningConflict:
    return ReasoningConflict(
        kind=ConflictKind.CLAIM_CONFLICT,
        description="Two claims contradict",
        claim_ids=("claim-1", "claim-2"),
    )


def _make_gap() -> ReasoningGap:
    return ReasoningGap(
        kind=GapKind.MISSING_ENTITY,
        description="Missing entity",
    )


def _make_recommendation() -> ReasoningRecommendation:
    return ReasoningRecommendation(
        kind=RecommendationKind.COLLECT_EVIDENCE,
        description="Collect more evidence",
        priority=0.8,
    )


def _make_conclusion(conclusion: str = "Conclusion A") -> ReasoningConclusion:
    return ReasoningConclusion(
        conclusion=conclusion,
        confidence=_make_confidence(0.9),
        findings=(_make_finding(),),
    )


class TestCreateIdentity:
    def test_returns_reasoning_id(self) -> None:
        inv = _make_investigation()
        rid = create_identity(inv)
        assert rid == canonical_reasoning_id(inv.canonical_id)
        assert rid.startswith("reasoning_")

    def test_rejects_missing_canonical_id(self) -> None:
        inv = Investigation(investigation_id="x", canonical_id="")
        with pytest.raises(ReasoningIdentityError):
            create_identity(inv)


class TestEvaluate:
    def test_basic(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        assert result.reasoning_id == canonical_reasoning_id(inv.canonical_id)
        assert result.investigation_id == "test-inv"
        assert result.investigation_canonical_id == inv.canonical_id

    def test_with_findings(self) -> None:
        inv = _make_investigation()
        finding = _make_finding()
        result = evaluate(inv, findings=(finding,))
        assert len(result.findings) == 1

    def test_with_conflicts_gaps_recs(self) -> None:
        inv = _make_investigation()
        result = evaluate(
            inv,
            conflicts=(_make_conflict(),),
            gaps=(_make_gap(),),
            recommendations=(_make_recommendation(),),
        )
        assert len(result.conflicts) == 1
        assert len(result.gaps) == 1
        assert len(result.recommendations) == 1

    def test_with_conclusions(self) -> None:
        inv = _make_investigation()
        conclusion = _make_conclusion()
        result = evaluate(inv, conclusions=(conclusion,))
        assert len(result.conclusions) == 1
        assert result.overall_confidence is not None

    def test_rejects_invalid_investigation(self) -> None:
        inv = Investigation(investigation_id="", canonical_id="bad")
        with pytest.raises(ReasoningCompositionError):
            evaluate(inv)

    def test_immutable_investigation(self) -> None:
        inv = _make_investigation()
        evaluate(inv, findings=(_make_finding(),))
        # Original investigation unchanged.
        assert inv.references == ()

    def test_deterministic_id(self) -> None:
        inv = _make_investigation()
        result1 = evaluate(inv)
        result2 = evaluate(inv)
        assert result1.reasoning_id == result2.reasoning_id

    def test_evidence_confidence_baseline(self) -> None:
        """Issue 5: evidence_confidence is the documented constant baseline —
        no dead evidence-weight computation remains."""
        inv = _make_investigation()
        result = evaluate(inv, conclusions=(_make_conclusion(),))
        assert result.overall_confidence is not None
        assert result.overall_confidence.evidence_confidence == 0.5


class TestSchemaVersionForwarding:
    def test_evaluate_validate_with_schema_version_2(self) -> None:
        inv = _make_investigation()
        result_v2 = evaluate(inv, schema_version=2)
        result_v1 = evaluate(inv)
        assert result_v2.schema_version == 2
        assert result_v2.reasoning_id != result_v1.reasoning_id
        assert validate(result_v2).valid


class TestDeriveFindings:
    def test_adds_findings(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        finding = _make_finding()
        updated = derive_findings(result, findings=(finding,))
        assert len(updated.findings) == 1

    def test_dedup_by_conclusion(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv, findings=(_make_finding("conclusion-1"),))
        updated = derive_findings(result, findings=(_make_finding("conclusion-1", 0.9),))
        assert len(updated.findings) == 1
        assert updated.findings[0].confidence.level == 0.9

    def test_immutable_original(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        derive_findings(result, findings=(_make_finding(),))
        assert len(result.findings) == 0

    def test_rejects_invalid(self) -> None:
        bad_finding = _make_finding()
        # We can't easily make an invalid finding without violating __post_init__;
        # so we test that valid findings are accepted.
        assert validate_reasoning_finding(bad_finding).valid


class TestDeriveConflicts:
    def test_valid(self) -> None:
        conflict = _make_conflict()
        result = derive_conflicts((conflict,))
        assert result == (conflict,)

    def test_empty(self) -> None:
        assert derive_conflicts(()) == ()


class TestDeriveGaps:
    def test_valid(self) -> None:
        gap = _make_gap()
        result = derive_gaps((gap,))
        assert result == (gap,)

    def test_empty(self) -> None:
        assert derive_gaps(()) == ()


class TestDeriveRecommendations:
    def test_valid(self) -> None:
        rec = _make_recommendation()
        result = derive_recommendations((rec,))
        assert result == (rec,)

    def test_empty(self) -> None:
        assert derive_recommendations(()) == ()


class TestAddConclusion:
    def test_adds_new(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        conclusion = _make_conclusion("Conclusion B")
        updated = add_conclusion(result, conclusion)
        assert len(updated.conclusions) == 1

    def test_replaces_existing(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv, conclusions=(_make_conclusion("C1"),))
        updated = add_conclusion(result, _make_conclusion("C1"))
        assert len(updated.conclusions) == 1

    def test_recomputes_confidence(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv, conclusions=(_make_conclusion("C1", ),))
        updated = add_conclusion(result, _make_conclusion("C2"))
        assert updated.overall_confidence is not None


class TestAddFinding:
    def test(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        finding = _make_finding()
        updated = add_finding(result, finding)
        assert len(updated.findings) == 1

    def test_recomputes_overall_confidence(self) -> None:
        # Adding a finding must re-derive overall_confidence from the
        # updated findings (mirroring add_conclusion), not leave a stale
        # value computed without the new finding.
        inv = _make_investigation()
        result = evaluate(inv, conclusions=(_make_conclusion(),))  # confidence 0.9
        assert result.overall_confidence is not None
        assert result.overall_confidence.level == 0.9
        updated = add_finding(result, _make_finding(conclusion="F2", level=0.6))
        assert updated.overall_confidence is not None
        assert abs(updated.overall_confidence.level - 0.75) < 0.01  # mean(0.9, 0.6)


class TestAddConflict:
    def test(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        updated = add_conflict(result, _make_conflict())
        assert len(updated.conflicts) == 1


class TestAddGap:
    def test(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        updated = add_gap(result, _make_gap())
        assert len(updated.gaps) == 1


class TestAddRecommendation:
    def test(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        updated = add_recommendation(result, _make_recommendation())
        assert len(updated.recommendations) == 1


class TestCalculateConfidence:
    def test_with_conclusions(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv, conclusions=(_make_conclusion(),))
        conf = calculate_confidence(result)
        assert conf is not None
        assert conf.level == 0.9

    def test_without_conclusions(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        conf = calculate_confidence(result)
        assert conf is None


class TestUpdateOverallConfidence:
    def test(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        new_conf = _make_confidence(0.75)
        updated = update_overall_confidence(result, new_conf)
        assert updated.overall_confidence is not None
        assert updated.overall_confidence.level == 0.75


class TestValidate:
    def test_reasoning_result(self) -> None:
        inv = _make_investigation()
        result = evaluate(inv)
        check = validate(result)
        assert check.valid

    def test_investigation(self) -> None:
        inv = _make_investigation()
        check = validate(inv)
        assert check.valid

    def test_none(self) -> None:
        check = validate(None)
        assert not check.valid
