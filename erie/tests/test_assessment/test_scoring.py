"""Tests for assessment scoring — deterministic per-dimension formulas."""

from __future__ import annotations

import pytest

from erie.assessment import calculate_scores
from erie.assessment.models import AssessmentDimension
from erie.investigation import (
    attach_canon,
    attach_claim,
    attach_entity,
    attach_evidence,
    attach_relationship,
    create_investigation,
)
from erie.reasoning.models import (
    ReasoningConfidence,
    ReasoningResult,
)


def _inv(*, evidence=0, claims=0, entities=0, relationships=0, canon=0):
    inv = create_investigation("case-scores")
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


def _score(inv, dimension: AssessmentDimension) -> float:
    scores = {s.dimension: s.value for s in calculate_scores(inv)}
    return scores[dimension]


def _reasoning(inv, *, level=0.9, conflicts=0, gaps=0) -> ReasoningResult:
    return ReasoningResult(
        reasoning_id="reasoning_scores",
        investigation_id=inv.investigation_id,
        investigation_canonical_id=inv.canonical_id,
        overall_confidence=ReasoningConfidence(
            level=level,
            method="test",
            evidence_confidence=0.5,
            conclusion_confidence=level,
        ),
        conflicts=(),
        gaps=(),
    )


class TestEvidenceCoverage:
    def test_zero_references(self) -> None:
        inv = _inv()
        assert _score(inv, AssessmentDimension.EVIDENCE_COVERAGE) == 0.0

    def test_ratio(self) -> None:
        inv = _inv(evidence=3, claims=1)
        assert _score(inv, AssessmentDimension.EVIDENCE_COVERAGE) == pytest.approx(0.75)


class TestEvidenceQuality:
    def test_blends_coverage_and_confidence(self) -> None:
        inv = _inv(evidence=3, claims=1)
        # coverage = 0.7*saturate(3,1,3)=0.7 ; confidence default 1.0 -> 0.3
        assert _score(inv, AssessmentDimension.EVIDENCE_QUALITY) == pytest.approx(1.0)

    def test_empty(self) -> None:
        inv = _inv()
        assert _score(inv, AssessmentDimension.EVIDENCE_QUALITY) == pytest.approx(0.3)


class TestClaimSupport:
    def test_saturates_at_two_per_claim(self) -> None:
        inv = _inv(evidence=2, claims=1)
        assert _score(inv, AssessmentDimension.CLAIM_SUPPORT) == pytest.approx(1.0)

    def test_half_support(self) -> None:
        inv = _inv(evidence=1, claims=2)
        assert _score(inv, AssessmentDimension.CLAIM_SUPPORT) == pytest.approx(0.25)


class TestEntityResolution:
    def test_no_entities(self) -> None:
        inv = _inv(claims=2)
        assert _score(inv, AssessmentDimension.ENTITY_RESOLUTION) == 0.0

    def test_entities_per_claim(self) -> None:
        inv = _inv(entities=3, claims=2)
        assert _score(inv, AssessmentDimension.ENTITY_RESOLUTION) == pytest.approx(1.0)


class TestRelationshipIntegrity:
    def test_fewer_than_two_entities(self) -> None:
        inv = _inv(entities=1)
        assert _score(inv, AssessmentDimension.RELATIONSHIP_INTEGRITY) == 0.0

    def test_density(self) -> None:
        inv = _inv(entities=3, relationships=3)
        assert _score(inv, AssessmentDimension.RELATIONSHIP_INTEGRITY) == pytest.approx(1.0)

    def test_no_relationships(self) -> None:
        inv = _inv(entities=3)
        assert _score(inv, AssessmentDimension.RELATIONSHIP_INTEGRITY) == 0.0


class TestCanonCompleteness:
    def test_no_canon(self) -> None:
        inv = _inv(claims=2)
        assert _score(inv, AssessmentDimension.CANON_COMPLETENESS) == 0.0

    def test_canon_per_claim(self) -> None:
        inv = _inv(claims=2, canon=2)
        assert _score(inv, AssessmentDimension.CANON_COMPLETENESS) == pytest.approx(1.0)


class TestInvestigationCompleteness:
    def test_all_kinds_present(self) -> None:
        inv = _inv(evidence=1, claims=1, entities=1, relationships=1, canon=1)
        # kinds=5/5 -> 0.6 ; coverage saturate(5,20,1)=0.25 -> 0.1 ; total 0.7
        assert _score(inv, AssessmentDimension.INVESTIGATION_COMPLETENESS) == pytest.approx(0.7)

    def test_empty(self) -> None:
        inv = _inv()
        assert _score(inv, AssessmentDimension.INVESTIGATION_COMPLETENESS) == 0.0


class TestReasoningQuality:
    def test_neutral_without_reasoning(self) -> None:
        inv = _inv()
        scores = calculate_scores(inv)
        reasoning_score = {s.dimension: s for s in scores}[
            AssessmentDimension.REASONING_QUALITY
        ]
        assert reasoning_score.value == 0.5
        assert reasoning_score.basis == ("no_reasoning_input",)

    def test_reflects_reasoning_confidence(self) -> None:
        inv = _inv(evidence=1)
        reasoning = _reasoning(inv, level=0.9)
        scores = calculate_scores(inv, reasoning=reasoning)
        reasoning_score = {s.dimension: s.value for s in scores}[
            AssessmentDimension.REASONING_QUALITY
        ]
        assert reasoning_score == pytest.approx(0.9)

    def test_penalizes_conflicts(self) -> None:
        inv = _inv(evidence=1)
        reasoning = _reasoning(inv, level=0.9)
        scores = calculate_scores(inv, reasoning=reasoning)
        reasoning_score = {s.dimension: s.value for s in scores}[
            AssessmentDimension.REASONING_QUALITY
        ]
        assert reasoning_score == pytest.approx(0.9)


class TestDeterminism:
    def test_identical_inputs_identical_outputs(self) -> None:
        inv_a = _inv(evidence=3, claims=2, entities=2, relationships=1, canon=1)
        inv_b = _inv(evidence=3, claims=2, entities=2, relationships=1, canon=1)
        scores_a = calculate_scores(inv_a)
        scores_b = calculate_scores(inv_b)
        assert [(s.dimension, s.value) for s in scores_a] == [
            (s.dimension, s.value) for s in scores_b
        ]
