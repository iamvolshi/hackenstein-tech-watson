"""Tests for strategy validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.strategy import select_strategy
from erie.strategy.identity import canonical_strategy_id
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyIdentity,
    StrategyRankEntry,
    StrategyRanking,
    StrategyScore,
    StrategyScoreDimension,
    StrategySummary,
)
from erie.strategy.validation import (
    ValidationIssue,
    ValidationResult,
    validate_strategy,
    validate_strategy_candidate,
    validate_strategy_decision,
    validate_strategy_evaluation,
    validate_strategy_identity,
    validate_strategy_ranking,
    validate_strategy_score,
    validate_strategy_summary,
)


def _candidate(candidate_id: str) -> StrategyCandidate:
    inv = create_investigation("case-validation")
    plan = build_plan(inv)
    return StrategyCandidate(candidate_id=candidate_id, plan=plan)


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = StrategyIdentity(
            strategy_id=canonical_strategy_id("case-1"),
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert validate_strategy_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_strategy_identity(None).valid

    def test_wrong_strategy_id(self) -> None:
        identity = StrategyIdentity(
            strategy_id="strategy_wrong",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        result = validate_strategy_identity(identity)
        assert not result.valid
        assert any(i.code == "strategy_id_mismatch" for i in result.issues)


class TestValidateScore:
    def test_valid(self) -> None:
        score = StrategyScore(
            dimension=StrategyScoreDimension.CONFIDENCE, value=0.8
        )
        assert validate_strategy_score(score).valid

    def test_null(self) -> None:
        assert not validate_strategy_score(None).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            StrategyScore(dimension=StrategyScoreDimension.RISK, value=1.2)


class TestValidateCandidate:
    def test_valid(self) -> None:
        assert validate_strategy_candidate(_candidate("c1")).valid

    def test_null(self) -> None:
        assert not validate_strategy_candidate(None).valid

    def test_workflow_plan_mismatch(self) -> None:
        inv = create_investigation("case-valid")
        plan = build_plan(inv)
        from erie.execution import create_execution
        from erie.workflow import attach_execution, create_workflow

        other_inv = create_investigation("case-other")
        other_plan = build_plan(other_inv)
        workflow = attach_execution(
            create_workflow(other_plan), create_execution(other_plan)
        )
        candidate = StrategyCandidate(
            candidate_id="c1", plan=plan, workflow=workflow
        )
        result = validate_strategy_candidate(candidate)
        assert not result.valid
        assert any(i.code == "workflow_plan_mismatch" for i in result.issues)


class TestValidateEvaluation:
    def test_valid(self) -> None:
        score = StrategyScore(
            dimension=StrategyScoreDimension.CONFIDENCE, value=0.8
        )
        evaluation = StrategyEvaluation(
            candidate_id="c1",
            plan_id="plan_1",
            scores=(score,),
            overall_score=0.8,
        )
        assert validate_strategy_evaluation(evaluation).valid

    def test_null(self) -> None:
        assert not validate_strategy_evaluation(None).valid

    def test_overall_score_mismatch(self) -> None:
        score = StrategyScore(
            dimension=StrategyScoreDimension.CONFIDENCE, value=0.8
        )
        evaluation = StrategyEvaluation(
            candidate_id="c1",
            plan_id="plan_1",
            scores=(score,),
            overall_score=0.5,
        )
        result = validate_strategy_evaluation(evaluation)
        assert not result.valid
        assert any(i.code == "overall_score_mismatch" for i in result.issues)


class TestValidateRanking:
    def test_valid(self) -> None:
        ranking = StrategyRanking(
            entries=(
                StrategyRankEntry(candidate_id="c1", rank=1, overall_score=0.8),
                StrategyRankEntry(candidate_id="c2", rank=2, overall_score=0.6),
            )
        )
        assert validate_strategy_ranking(ranking).valid

    def test_null_ok(self) -> None:
        assert validate_strategy_ranking(None).valid

    def test_non_sequential_rank(self) -> None:
        ranking = StrategyRanking(
            entries=(
                StrategyRankEntry(candidate_id="c1", rank=1, overall_score=0.8),
                StrategyRankEntry(candidate_id="c2", rank=3, overall_score=0.6),
            )
        )
        result = validate_strategy_ranking(ranking)
        assert not result.valid
        assert any(i.code == "non_sequential_rank" for i in result.issues)

    def test_unordered_ranking(self) -> None:
        ranking = StrategyRanking(
            entries=(
                StrategyRankEntry(candidate_id="c1", rank=1, overall_score=0.6),
                StrategyRankEntry(candidate_id="c2", rank=2, overall_score=0.8),
            )
        )
        result = validate_strategy_ranking(ranking)
        assert not result.valid
        assert any(i.code == "unordered_ranking" for i in result.issues)

    def test_tie_break_order(self) -> None:
        ranking = StrategyRanking(
            entries=(
                StrategyRankEntry(candidate_id="c_b", rank=1, overall_score=0.8),
                StrategyRankEntry(candidate_id="c_a", rank=2, overall_score=0.8),
            )
        )
        result = validate_strategy_ranking(ranking)
        assert not result.valid
        assert any(i.code == "unordered_tie_break" for i in result.issues)


class TestValidateDecision:
    def test_valid(self) -> None:
        decision = StrategyDecision(
            selected_candidate_id="c1", rejected_candidate_ids=("c2",)
        )
        assert validate_strategy_decision(decision).valid

    def test_null_ok(self) -> None:
        assert validate_strategy_decision(None).valid

    def test_selected_in_rejected_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="not be in rejected"):
            StrategyDecision(
                selected_candidate_id="c1", rejected_candidate_ids=("c1",)
            )


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = StrategySummary(
            strategy_id="strategy_1",
            candidate_count=2,
            selected_candidate_id="c1",
            highest_score=0.8,
            lowest_score=0.6,
            average_score=0.7,
        )
        assert validate_strategy_summary(summary).valid

    def test_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="highest_score"):
            StrategySummary(highest_score=2.0)


class TestValidateStrategy:
    def test_valid_selected(self) -> None:
        inv = create_investigation("case-valid")
        candidates = (_candidate("c1"), _candidate("c2"))
        strategy = select_strategy(inv, candidates)
        assert validate_strategy(strategy).valid

    def test_null(self) -> None:
        assert not validate_strategy(None).valid

    def test_mismatched_strategy_id(self) -> None:
        inv = create_investigation("case-mismatch")
        strategy = Strategy(
            strategy_id="strategy_wrong",
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        result = validate_strategy(strategy)
        assert not result.valid
        assert any(i.code == "strategy_id_mismatch" for i in result.issues)

    def test_duplicate_candidates(self) -> None:
        inv = create_investigation("case-dupe")
        candidate = _candidate("c1")
        strategy = Strategy(
            strategy_id=canonical_strategy_id(inv.investigation_id),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
            candidates=(candidate, candidate),
        )
        result = validate_strategy(strategy)
        assert not result.valid
        assert any(i.code == "duplicate_candidate_id" for i in result.issues)

    def test_candidates_require_evaluations(self) -> None:
        inv = create_investigation("case-evals")
        strategy = Strategy(
            strategy_id=canonical_strategy_id(inv.investigation_id),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
            candidates=(_candidate("c1"),),
        )
        result = validate_strategy(strategy)
        assert not result.valid
        assert any(i.code == "missing_evaluations" for i in result.issues)

    def test_rejected_candidates_incomplete(self) -> None:
        inv = create_investigation("case-rejected")
        c1 = _candidate("c1")
        c2 = _candidate("c2")
        strategy = select_strategy(inv, (c1, c2))
        strategy = Strategy(
            strategy_id=strategy.strategy_id,
            investigation_id=strategy.investigation_id,
            investigation_canonical_id=strategy.investigation_canonical_id,
            candidates=strategy.candidates,
            evaluations=strategy.evaluations,
            ranking=strategy.ranking,
            decision=StrategyDecision(
                selected_candidate_id=strategy.decision.selected_candidate_id,
                rejected_candidate_ids=(),
            ),
            summary=strategy.summary,
        )
        result = validate_strategy(strategy)
        assert not result.valid
        assert any(i.code == "rejected_candidates_incomplete" for i in result.issues)
