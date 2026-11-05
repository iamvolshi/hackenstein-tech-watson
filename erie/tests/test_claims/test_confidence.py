"""Tests for composite confidence and status mapping.

Formula and thresholds preserved verbatim from SHERLOCK
(claimEngine.js:264-312; claimModel.js:55-62,64-74).
"""

from __future__ import annotations

import pytest

from erie.claims.confidence import (
    SCORE_CEIL,
    SCORE_FLOOR,
    claim_confidence,
    clamp_confidence,
    compute_confidence_factors,
)
from erie.claims.models import ClaimStatus, ConfidenceFactors, confidence_to_status


def factors(
    ev: list[str],
    fd: list[str],
    sp: list[str],
    con: int,
    w: dict[str, float] | None = None,
) -> ConfidenceFactors:
    return compute_confidence_factors(
        evidence_ids=tuple(ev),
        finding_ids=tuple(fd),
        specialists=tuple(sp),
        contradiction_count=con,
        evidence_weights=w,
    )


class TestStatusThresholds:
    @pytest.mark.parametrize(
        "confidence,expected",
        [
            (0.85, ClaimStatus.CONFIRMED),
            (1.0, ClaimStatus.CONFIRMED),
            (0.84, ClaimStatus.SUPPORTED),
            (0.65, ClaimStatus.SUPPORTED),
            (0.649, ClaimStatus.LIKELY),
            (0.45, ClaimStatus.LIKELY),
            (0.449, ClaimStatus.POSSIBLE),
            (0.25, ClaimStatus.POSSIBLE),
            (0.249, ClaimStatus.UNKNOWN),
            (0.0, ClaimStatus.UNKNOWN),
        ],
    )
    def test_threshold_mapping(self, confidence: float, expected: ClaimStatus) -> None:
        assert confidence_to_status(confidence) == expected

    def test_none_maps_to_unknown(self) -> None:
        assert confidence_to_status(None) == ClaimStatus.UNKNOWN


class TestConfidenceFormula:
    def test_empty_inputs_use_default_weight(self) -> None:
        # avgEvidenceWeight=0.5, sourceCount=0, specialists=0, contradiction=0
        # base = 0.5*0.5 + 0 + 0 = 0.25 ; score = 0.25 -> possible
        f = factors([], [], [], 0)
        assert f.evidence_weight == 0.5
        assert f.corroboration == 0.0
        assert f.source_diversity == 0.0
        assert f.contradiction_penalty == 0.0
        assert f.base_score == 0.25
        assert f.score == 0.25

    def test_evidence_weights_averaged(self) -> None:
        f = factors(
            ["e1", "e2"], ["f1"], ["s1", "s2"], 0, {"e1": 0.9, "e2": 0.7}
        )
        assert f.evidence_weight == 0.8
        assert f.corroboration == 0.6  # 3 sources / 5
        assert f.source_diversity == round(2 / 3, 2)
        assert f.contradiction_penalty == 0.0
        assert f.base_score == 0.71
        assert f.score == 0.71

    def test_missing_weights_fall_back_to_default(self) -> None:
        """Missing weights contribute DEFAULT_EVIDENCE_WEIGHT, not drop out."""
        from erie.claims.confidence import DEFAULT_EVIDENCE_WEIGHT

        assert DEFAULT_EVIDENCE_WEIGHT == 0.5
        f = factors(["e1", "e2"], [], [], 0, {"e1": 0.9})
        assert f.evidence_weight == (0.9 + DEFAULT_EVIDENCE_WEIGHT) / 2

    def test_all_missing_weights_use_default(self) -> None:
        from erie.claims.confidence import DEFAULT_EVIDENCE_WEIGHT

        f = factors(["e1", "e2"], [], [], 0, {"e1": None, "e2": None})  # type: ignore[dict-item]
        assert f.evidence_weight == DEFAULT_EVIDENCE_WEIGHT

    def test_contradiction_penalty(self) -> None:
        f = factors([], [], [], 3)
        assert f.contradiction_penalty == round(3 * 0.15, 2)
        assert f.score == SCORE_FLOOR  # 0.25 - 0.45 clamped to 0.05

    def test_contradiction_penalty_capped(self) -> None:
        f = factors([], [], [], 4)
        assert f.contradiction_penalty == 0.45

    def test_corroboration_capped_at_five(self) -> None:
        f = factors(
            ["e1", "e2", "e3", "e4", "e5", "e6"], [], [], 0
        )
        assert f.corroboration == 1.0

    def test_source_diversity_capped_at_three(self) -> None:
        f = factors(["e1", "e2"], ["f1"], ["s1", "s2", "s3", "s4"], 0)
        assert f.source_diversity == 1.0
        assert f.score == 0.63

    def test_score_floored_at_0_05(self) -> None:
        f = factors([], [], [], 5)
        assert f.score == SCORE_FLOOR

    def test_score_ceiled_at_0_98(self) -> None:
        # Max reachable base is 0.5*0.5 + 1.0*0.3 + 1.0*0.2 = 0.75 < 0.98,
        # so the ceiling is a safety clamp; assert it never exceeds ceil.
        f = factors(
            ["e1"] * 6, ["f1"], ["s1", "s2", "s3"], 0,
            {"e" + str(i): 1.0 for i in range(6)},
        )
        assert f.score <= SCORE_CEIL

    def test_two_decimal_places(self) -> None:
        f = factors(["e1", "e2"], ["f1"], ["s1", "s2"], 0, {"e1": 0.9, "e2": 0.7})
        assert round(f.score, 2) == f.score

    def test_claim_confidence_returns_tuple(self) -> None:
        score_val, status, factors = claim_confidence(
            ("e1", "e2"), ("f1",), ("s1", "s2"), 0, {"e1": 0.9, "e2": 0.7}
        )
        assert score_val == factors.score
        assert status == confidence_to_status(score_val)


class TestClampConfidence:
    def test_clamps_high(self) -> None:
        assert clamp_confidence(1.5) == 1.0

    def test_clamps_low(self) -> None:
        assert clamp_confidence(-0.2) == 0.0

    def test_none_defaults_to_half(self) -> None:
        # SHERLOCK createClaim defaults a missing confidence to 0.5 (claimEngine.js:73).
        assert clamp_confidence(None) == 0.5

    @pytest.mark.parametrize("value", [0.0, 0.5, 1.0])
    def test_in_range_unchanged(self, value: float) -> None:
        assert clamp_confidence(value) == value


@pytest.mark.parametrize("weight", [float("nan"), float("inf"), float("-inf"), -0.1, 1.1])
def test_invalid_evidence_weight_is_rejected(weight: float) -> None:
    with pytest.raises(ValueError, match="evidence weights"):
        factors(["e1"], [], [], 0, {"e1": weight})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_clamp_confidence_rejects_non_finite_values(value: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        clamp_confidence(value)


def test_confidence_rejects_boolean_contradiction_count() -> None:
    with pytest.raises(ValueError, match="non-negative integer"):
        factors([], [], [], True)


@pytest.mark.parametrize(
    "confidence",
    [float("nan"), float("inf"), float("-inf"), -0.1, 1.1, True],
)
def test_confidence_to_status_rejects_invalid_values(confidence: float) -> None:
    with pytest.raises(ValueError, match="finite number"):
        confidence_to_status(confidence)  # type: ignore[arg-type]
