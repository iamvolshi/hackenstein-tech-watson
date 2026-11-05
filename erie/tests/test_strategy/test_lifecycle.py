"""Tests for strategy lifecycle — pure, immutable, deterministic selection."""

from __future__ import annotations

import pytest

from erie.execution import (
    complete_step,
    create_execution,
    start_step,
)
from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.strategy import (
    create_identity,
    derive_summary,
    evaluate_candidate,
    evaluate_candidates,
    rank_candidates,
    select_strategy,
    validate,
)
from erie.strategy.exceptions import (
    StrategyCompositionError,
    StrategyIdentityError,
    StrategySelectionError,
)
from erie.strategy.identity import strategy_identity
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyIdentity,
    StrategyRanking,
    StrategyScoreDimension,
    StrategySummary,
)
from erie.strategy.validation import validate_strategy_identity
from erie.workflow import attach_execution, create_workflow


def _candidate(candidate_id: str, *, with_workflow: bool = False) -> StrategyCandidate:
    inv = create_investigation("case-strategy")
    plan = build_plan(inv)
    if not with_workflow:
        return StrategyCandidate(candidate_id=candidate_id, plan=plan)
    execution = create_execution(plan)
    for step in list(execution.steps):
        execution = start_step(execution, step.step_id)
        execution = complete_step(execution, step.step_id)
    workflow = attach_execution(create_workflow(plan), execution)
    return StrategyCandidate(candidate_id=candidate_id, plan=plan, workflow=workflow)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        inv = create_investigation("case-id")
        assert create_identity(inv) == create_identity(inv)

    def test_prefix(self) -> None:
        inv = create_investigation("case-id")
        assert create_identity(inv).startswith("strategy_")

    def test_rejects_missing_investigation_id(self) -> None:
        class _Broken:
            investigation_id = ""

        with pytest.raises(StrategyIdentityError, match="required"):
            create_identity(_Broken())  # type: ignore[arg-type]


class TestEvaluateCandidate:
    def test_all_dimensions_scored(self) -> None:
        candidate = _candidate("c1")
        evaluation = evaluate_candidate(candidate)
        assert len(evaluation.scores) == len(StrategyScoreDimension)
        dims = {score.dimension for score in evaluation.scores}
        assert dims == set(StrategyScoreDimension)

    def test_values_in_range(self) -> None:
        candidate = _candidate("c1")
        evaluation = evaluate_candidate(candidate)
        assert 0.0 <= evaluation.overall_score <= 1.0
        for score in evaluation.scores:
            assert 0.0 <= score.value <= 1.0

    def test_deterministic(self) -> None:
        candidate = _candidate("c1")
        e1 = evaluate_candidate(candidate)
        e2 = evaluate_candidate(candidate)
        assert e1.overall_score == e2.overall_score
        assert [(s.dimension, s.value) for s in e1.scores] == [
            (s.dimension, s.value) for s in e2.scores
        ]

    def test_rejects_none(self) -> None:
        with pytest.raises(StrategyCompositionError, match="None"):
            evaluate_candidate(None)  # type: ignore[arg-type]

    def test_workflow_readiness_raises_score(self) -> None:
        plain = _candidate("c_plain")
        ready = _candidate("c_ready", with_workflow=True)
        e_plain = evaluate_candidate(plain)
        e_ready = evaluate_candidate(ready)
        plain_readiness = next(
            s.value
            for s in e_plain.scores
            if s.dimension == StrategyScoreDimension.EXECUTION_READINESS
        )
        ready_readiness = next(
            s.value
            for s in e_ready.scores
            if s.dimension == StrategyScoreDimension.EXECUTION_READINESS
        )
        assert ready_readiness > plain_readiness


class TestEvaluateCandidates:
    def test_one_evaluation_per_candidate(self) -> None:
        candidates = (_candidate("c1"), _candidate("c2"), _candidate("c3"))
        evaluations = evaluate_candidates(candidates)
        assert len(evaluations) == 3
        assert {e.candidate_id for e in evaluations} == {"c1", "c2", "c3"}

    def test_sorted_by_candidate_id(self) -> None:
        candidates = (_candidate("c_b"), _candidate("c_a"))
        evaluations = evaluate_candidates(candidates)
        assert [e.candidate_id for e in evaluations] == ["c_a", "c_b"]


class TestRankCandidates:
    def test_sequential_ranks(self) -> None:
        candidates = (_candidate("c1"), _candidate("c2"), _candidate("c3"))
        evaluations = evaluate_candidates(candidates)
        ranking = rank_candidates(evaluations)
        assert [entry.rank for entry in ranking.entries] == [1, 2, 3]

    def test_deterministic_ordering(self) -> None:
        candidates = (_candidate("c1"), _candidate("c2"))
        ranking = rank_candidates(evaluate_candidates(candidates))
        scores = [entry.overall_score for entry in ranking.entries]
        assert scores == sorted(scores, reverse=True)

    def test_deterministic(self) -> None:
        candidates = (_candidate("c1"), _candidate("c2"))
        r1 = rank_candidates(evaluate_candidates(candidates))
        r2 = rank_candidates(evaluate_candidates(candidates))
        assert [(e.candidate_id, e.rank) for e in r1.entries] == [
            (e.candidate_id, e.rank) for e in r2.entries
        ]

    def test_returns_ranking_model(self) -> None:
        candidates = (_candidate("c1"),)
        ranking = rank_candidates(evaluate_candidates(candidates))
        assert isinstance(ranking, StrategyRanking)


class TestSelectStrategy:
    def test_selects_highest_ranked(self) -> None:
        inv = create_investigation("case-select")
        candidates = (
            _candidate("c_plain"),
            _candidate("c_ready", with_workflow=True),
        )
        strategy = select_strategy(inv, candidates)
        assert isinstance(strategy, Strategy)
        assert strategy.decision is not None
        assert (
            strategy.decision.selected_candidate_id
            == strategy.ranking.entries[0].candidate_id
        )

    def test_rejected_are_the_others(self) -> None:
        inv = create_investigation("case-select")
        candidates = (_candidate("c1"), _candidate("c2"), _candidate("c3"))
        strategy = select_strategy(inv, candidates)
        assert strategy.decision is not None
        selected = strategy.decision.selected_candidate_id
        rejected = strategy.decision.rejected_candidate_ids
        assert set(rejected) == {"c1", "c2", "c3"} - {selected}
        assert selected not in rejected

    def test_deterministic(self) -> None:
        inv = create_investigation("case-select")
        candidates = (_candidate("c1"), _candidate("c2"))
        s1 = select_strategy(inv, candidates)
        s2 = select_strategy(inv, candidates)
        assert s1.strategy_id == s2.strategy_id
        assert s1.decision.selected_candidate_id == s2.decision.selected_candidate_id
        assert [(e.rank, e.candidate_id) for e in s1.ranking.entries] == [
            (e.rank, e.candidate_id) for e in s2.ranking.entries
        ]

    def test_does_not_mutate_plans(self) -> None:
        inv = create_investigation("case-select")
        candidates = (_candidate("c1"), _candidate("c2"))
        plans_before = [
            [s.step_id for s in candidate.plan.steps] for candidate in candidates
        ]
        select_strategy(inv, candidates)
        plans_after = [
            [s.step_id for s in candidate.plan.steps] for candidate in candidates
        ]
        assert plans_before == plans_after

    def test_rejects_empty_candidates(self) -> None:
        inv = create_investigation("case-select")
        with pytest.raises(StrategySelectionError, match="At least one candidate"):
            select_strategy(inv, ())

    def test_rejects_none_investigation(self) -> None:
        with pytest.raises(StrategyCompositionError, match="None"):
            select_strategy(None, (_candidate("c1"),))  # type: ignore[arg-type]


class TestSchemaVersionForwarding:
    def test_select_strategy_validate_with_schema_version_2(self) -> None:
        inv = create_investigation("case-v2")
        candidates = (_candidate("c1"), _candidate("c2"))
        strategy_v2 = select_strategy(inv, candidates, schema_version=2)
        strategy_v1 = select_strategy(inv, candidates)
        assert strategy_v2.schema_version == 2
        assert strategy_v2.strategy_id != strategy_v1.strategy_id
        assert validate(strategy_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        inv = create_investigation("case-v2")
        identity = strategy_identity(inv, schema_version=2)
        assert identity.schema_version == 2
        assert validate_strategy_identity(identity).valid


class TestDeriveSummary:
    def test_derives_scores(self) -> None:
        inv = create_investigation("case-summary")
        candidates = (_candidate("c1"), _candidate("c2"))
        strategy = select_strategy(inv, candidates)
        summary = derive_summary(strategy)
        assert isinstance(summary, StrategySummary)
        assert summary.candidate_count == 2
        assert summary.highest_score >= summary.lowest_score
        expected_average = round(
            (summary.highest_score + summary.lowest_score) / 2, 4
        )
        assert summary.average_score == pytest.approx(expected_average, abs=1e-4)

    def test_rejects_none(self) -> None:
        with pytest.raises(StrategyCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_strategy(self) -> None:
        inv = create_investigation("case-valid")
        strategy = select_strategy(inv, (_candidate("c1"),))
        assert validate(strategy).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        inv = create_investigation("case-valid")
        identity = StrategyIdentity(
            strategy_id=create_identity(inv),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        assert validate(identity).valid

    def test_candidate(self) -> None:
        assert validate(_candidate("c1")).valid

    def test_evaluation(self) -> None:
        assert validate(evaluate_candidate(_candidate("c1"))).valid

    def test_ranking(self) -> None:
        candidates = (_candidate("c1"), _candidate("c2"))
        assert validate(rank_candidates(evaluate_candidates(candidates))).valid
