"""Tests for strategy models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyRankEntry,
    StrategyRanking,
    StrategyScore,
    StrategyScoreDimension,
    StrategySummary,
)


def _candidate(candidate_id: str = "candidate_1") -> StrategyCandidate:
    inv = create_investigation("case-strategy")
    plan = build_plan(inv)
    return StrategyCandidate(candidate_id=candidate_id, plan=plan)


class TestStrategyCandidate:
    def test_construct(self) -> None:
        candidate = _candidate()
        assert candidate.candidate_id == "candidate_1"
        assert candidate.plan is not None
        assert candidate.workflow is None

    def test_rejects_empty_candidate_id(self) -> None:
        with pytest.raises(ValueError, match="candidate_id is required"):
            _candidate("")

    def test_rejects_none_plan(self) -> None:
        with pytest.raises(ValueError, match="plan is required"):
            StrategyCandidate(candidate_id="c1", plan=None)  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        candidate = _candidate()
        with pytest.raises(AttributeError):
            candidate.candidate_id = "x"  # type: ignore[misc]


class TestStrategyScore:
    def test_construct(self) -> None:
        score = StrategyScore(
            dimension=StrategyScoreDimension.CONFIDENCE,
            value=0.8,
            basis=("reasoning_confidence",),
        )
        assert score.dimension == StrategyScoreDimension.CONFIDENCE
        assert score.value == 0.8

    def test_rejects_value_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            StrategyScore(dimension=StrategyScoreDimension.RISK, value=1.5)

    def test_rejects_invalid_dimension(self) -> None:
        with pytest.raises(ValueError, match="dimension"):
            StrategyScore(dimension="bogus", value=0.5)  # type: ignore[arg-type]

    def test_rejects_nonpositive_weight(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            StrategyScore(
                dimension=StrategyScoreDimension.RISK, value=0.5, weight=0.0
            )

    def test_frozen(self) -> None:
        score = StrategyScore(dimension=StrategyScoreDimension.RISK, value=0.5)
        with pytest.raises(AttributeError):
            score.value = 0.9  # type: ignore[misc]


class TestStrategyEvaluation:
    def test_construct(self) -> None:
        evaluation = StrategyEvaluation(
            candidate_id="candidate_1",
            plan_id="plan_1",
            overall_score=0.7,
        )
        assert evaluation.overall_score == 0.7

    def test_rejects_score_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="overall_score"):
            StrategyEvaluation(
                candidate_id="c1", plan_id="p1", overall_score=1.5
            )

    def test_rejects_empty_candidate_id(self) -> None:
        with pytest.raises(ValueError, match="candidate_id is required"):
            StrategyEvaluation(candidate_id="", plan_id="p1", overall_score=0.5)

    def test_frozen(self) -> None:
        evaluation = StrategyEvaluation(
            candidate_id="c1", plan_id="p1", overall_score=0.5
        )
        with pytest.raises(AttributeError):
            evaluation.overall_score = 0.9  # type: ignore[misc]


class TestStrategyRankEntry:
    def test_construct(self) -> None:
        entry = StrategyRankEntry(
            candidate_id="c1", rank=1, overall_score=0.8
        )
        assert entry.rank == 1
        assert entry.overall_score == 0.8

    def test_rejects_rank_less_than_one(self) -> None:
        with pytest.raises(ValueError, match="rank"):
            StrategyRankEntry(candidate_id="c1", rank=0, overall_score=0.8)

    def test_rejects_score_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="overall_score"):
            StrategyRankEntry(candidate_id="c1", rank=1, overall_score=1.5)


class TestStrategyRanking:
    def test_defaults(self) -> None:
        ranking = StrategyRanking()
        assert ranking.entries == ()

    def test_construct(self) -> None:
        entry = StrategyRankEntry(candidate_id="c1", rank=1, overall_score=0.8)
        ranking = StrategyRanking(entries=(entry,))
        assert len(ranking.entries) == 1

    def test_frozen(self) -> None:
        ranking = StrategyRanking()
        with pytest.raises(AttributeError):
            ranking.entries = ()  # type: ignore[misc]


class TestStrategyDecision:
    def test_construct(self) -> None:
        decision = StrategyDecision(
            selected_candidate_id="c1",
            rejected_candidate_ids=("c2", "c3"),
        )
        assert decision.selected_candidate_id == "c1"
        assert decision.rejected_candidate_ids == ("c2", "c3")

    def test_rejects_empty_selected(self) -> None:
        with pytest.raises(ValueError, match="selected_candidate_id is required"):
            StrategyDecision(selected_candidate_id="")

    def test_rejects_selected_in_rejected(self) -> None:
        with pytest.raises(ValueError, match="not be in rejected"):
            StrategyDecision(
                selected_candidate_id="c1", rejected_candidate_ids=("c1",)
            )

    def test_frozen(self) -> None:
        decision = StrategyDecision(selected_candidate_id="c1")
        with pytest.raises(AttributeError):
            decision.selected_candidate_id = "c2"  # type: ignore[misc]


class TestStrategySummary:
    def test_defaults(self) -> None:
        summary = StrategySummary()
        assert summary.candidate_count == 0
        assert summary.highest_score == 0.0

    def test_rejects_negative_count(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            StrategySummary(candidate_count=-1)

    def test_rejects_score_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="highest_score"):
            StrategySummary(highest_score=1.5)

    def test_frozen(self) -> None:
        summary = StrategySummary()
        with pytest.raises(AttributeError):
            summary.candidate_count = 2  # type: ignore[misc]


class TestStrategy:
    def test_construct(self) -> None:
        strategy = Strategy(
            strategy_id="strategy_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert strategy.strategy_id == "strategy_abc"
        assert strategy.candidates == ()
        assert strategy.decision is None

    def test_str(self) -> None:
        strategy = Strategy(
            strategy_id="strategy_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert str(strategy) == "strategy_abc"

    def test_frozen(self) -> None:
        strategy = Strategy(
            strategy_id="strategy_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            strategy.investigation_id = "case-2"  # type: ignore[misc]
