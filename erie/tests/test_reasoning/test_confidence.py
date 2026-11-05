"""Tests for reasoning confidence model and lifecycle integration."""

from __future__ import annotations

import pytest

from erie.reasoning.models import (
    ReasoningConclusion,
    ReasoningConfidence,
)


class TestReasoningConfidenceModel:
    def test_defaults(self) -> None:
        conf = ReasoningConfidence(
            level=0.0, method="baseline", evidence_confidence=0.0, conclusion_confidence=0.0
        )
        assert conf.level == 0.0

    def test_full_values(self) -> None:
        conf = ReasoningConfidence(
            level=1.0, method="formula", evidence_confidence=1.0, conclusion_confidence=1.0,
            evidence_ids=("ev1",), claim_ids=("c1",), sources=("src",), weight=2.0,
        )
        assert conf.level == 1.0
        assert conf.weight == 2.0

    def test_all_bounds(self) -> None:
        # Valid at 0
        c0 = ReasoningConfidence(level=0.0, method="x", evidence_confidence=0.0, conclusion_confidence=0.0)
        assert c0.level == 0.0
        # Valid at 1
        c1 = ReasoningConfidence(level=1.0, method="x", evidence_confidence=1.0, conclusion_confidence=1.0)
        assert c1.level == 1.0
        # Invalid at 1.0001
        with pytest.raises(ValueError):
            ReasoningConfidence(level=1.0001, method="x", evidence_confidence=0.5, conclusion_confidence=0.5)


class TestConfidenceInheritance:
    def test_overall_inherits_from_conclusions(self) -> None:
        from erie.reasoning.lifecycle import _compute_overall_confidence

        conf = ReasoningConfidence(level=0.8, method="manual", evidence_confidence=0.8, conclusion_confidence=0.8)
        conclusion = ReasoningConclusion(conclusion="test", confidence=conf)
        overall = _compute_overall_confidence((conclusion,), (), (), ())
        assert overall is not None
        assert overall.level == 0.8
