"""Tests for temporal confidence computation."""

from __future__ import annotations

import pytest

from erie.tempus.confidence import (
    TEMPORAL_CONFIDENCE_CEILING,
    TEMPORAL_CONFIDENCE_FLOOR,
    compute_temporal_confidence,
    confidence_factors,
)
from erie.tempus.models import (
    TimestampAuthority,
)


class TestComputeTemporalConfidence:
    def test_l1_full_confidence(self) -> None:
        tc = compute_temporal_confidence(authority=TimestampAuthority.L1)
        assert tc.level == 0.55
        assert tc.evidence_count == 0

    def test_l3_low_confidence(self) -> None:
        tc = compute_temporal_confidence(authority=TimestampAuthority.L3)
        assert 0.0 <= tc.level <= TEMPORAL_CONFIDENCE_CEILING

    def test_corroboration_boosts(self) -> None:
        no_corr = compute_temporal_confidence(
            authority=TimestampAuthority.L2, corroboration_count=0
        )
        with_corr = compute_temporal_confidence(
            authority=TimestampAuthority.L2, corroboration_count=3
        )
        assert with_corr.level >= no_corr.level

    def test_contradiction_penalty(self) -> None:
        no_penalty = compute_temporal_confidence(
            authority=TimestampAuthority.L1, contradiction_count=0
        )
        with_penalty = compute_temporal_confidence(
            authority=TimestampAuthority.L1, contradiction_count=5
        )
        assert with_penalty.level <= no_penalty.level

    def test_evidence_weight(self) -> None:
        low = compute_temporal_confidence(authority=TimestampAuthority.L1, evidence_weight=0.1)
        high = compute_temporal_confidence(authority=TimestampAuthority.L1, evidence_weight=0.9)
        assert high.level >= low.level

    def test_fallback_evidence_weight(self) -> None:
        tc = compute_temporal_confidence(authority=TimestampAuthority.L1, evidence_weight=None)
        assert tc.evidence_count == 0

    def test_floor_respected(self) -> None:
        tc = compute_temporal_confidence(
            authority=TimestampAuthority.L3,
            contradiction_count=100,
        )
        assert tc.level >= TEMPORAL_CONFIDENCE_FLOOR

    def test_ceiling_respected(self) -> None:
        tc = compute_temporal_confidence(
            authority=TimestampAuthority.L1,
            corroboration_count=100,
            evidence_weight=1.0,
        )
        assert tc.level <= TEMPORAL_CONFIDENCE_CEILING

    def test_evidence_count_preserves_large_integer(self) -> None:
        count = 2**60 + 1
        tc = compute_temporal_confidence(evidence_count=count)

        factors = confidence_factors(tc)

        assert factors["evidence_count"] == count
        assert isinstance(factors["evidence_count"], int)

    def test_evidence_count_recorded(self) -> None:
        tc = compute_temporal_confidence(
            authority=TimestampAuthority.L1, evidence_count=5
        )
        assert tc.evidence_count == 5

    def test_negative_evidence_weight_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_temporal_confidence(evidence_weight=-0.1)

    def test_oversized_evidence_weight_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_temporal_confidence(evidence_weight=1.5)

    def test_negative_corroboration_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_temporal_confidence(corroboration_count=-1)

    def test_negative_contradiction_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_temporal_confidence(contradiction_count=-1)

    def test_negative_evidence_count_raises(self) -> None:
        with pytest.raises(ValueError):
            compute_temporal_confidence(evidence_count=-1)


class TestConfidenceFactors:
    def test_returns_dict(self) -> None:
        tc = compute_temporal_confidence(authority=TimestampAuthority.L1)
        factors = confidence_factors(tc)
        assert "level" in factors
        assert "evidence_count" in factors
        assert "authority" in factors
        assert factors["level"] == tc.level


@pytest.mark.parametrize("weight", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_evidence_weight_raises(weight: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        compute_temporal_confidence(evidence_weight=weight)


@pytest.mark.parametrize("count", [True, 1.5])
def test_non_integer_counts_raise(count: int | float) -> None:
    with pytest.raises(ValueError, match="non-negative integer"):
        compute_temporal_confidence(corroboration_count=count)  # type: ignore[arg-type]


def test_raw_authority_string_is_rejected() -> None:
    with pytest.raises(ValueError, match="TimestampAuthority"):
        compute_temporal_confidence(authority="l1")  # type: ignore[arg-type]


@pytest.mark.parametrize("level", [float("nan"), float("inf"), float("-inf")])
def test_temporal_confidence_model_rejects_non_finite_level(level: float) -> None:
    from erie.tempus.models import TemporalConfidence

    with pytest.raises(ValueError, match="finite"):
        TemporalConfidence(level=level)


def test_huge_counts_are_capped_before_float_arithmetic() -> None:
    huge = 10**1000

    confidence = compute_temporal_confidence(
        corroboration_count=huge,
        contradiction_count=huge,
        evidence_count=huge,
    )

    assert confidence.level == 0.55
    assert confidence.evidence_count == huge
