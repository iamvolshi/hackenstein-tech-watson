"""Tests for the strategy package — exports and integration."""

from __future__ import annotations

import erie.strategy as strategy_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(strategy_pkg, "StrategyIdentity")
        assert hasattr(strategy_pkg, "canonical_strategy_id")
        assert hasattr(strategy_pkg, "canonical_candidate_id")
        assert hasattr(strategy_pkg, "strategy_identity")
        assert hasattr(strategy_pkg, "is_strategy_id")
        assert hasattr(strategy_pkg, "STRATEGY_PREFIX")
        assert hasattr(strategy_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(strategy_pkg, "Strategy")
        assert hasattr(strategy_pkg, "StrategyCandidate")
        assert hasattr(strategy_pkg, "StrategyEvaluation")
        assert hasattr(strategy_pkg, "StrategyDecision")
        assert hasattr(strategy_pkg, "StrategyScore")
        assert hasattr(strategy_pkg, "StrategyScoreDimension")
        assert hasattr(strategy_pkg, "StrategyRanking")
        assert hasattr(strategy_pkg, "StrategyRankEntry")
        assert hasattr(strategy_pkg, "StrategySummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(strategy_pkg, "select_strategy")
        assert hasattr(strategy_pkg, "evaluate_candidates")
        assert hasattr(strategy_pkg, "evaluate_candidate")
        assert hasattr(strategy_pkg, "rank_candidates")
        assert hasattr(strategy_pkg, "derive_summary")
        assert hasattr(strategy_pkg, "create_identity")
        assert hasattr(strategy_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(strategy_pkg, "ValidationIssue")
        assert hasattr(strategy_pkg, "ValidationResult")
        assert hasattr(strategy_pkg, "validate_strategy")
        assert hasattr(strategy_pkg, "validate_strategy_candidate")
        assert hasattr(strategy_pkg, "validate_strategy_ranking")
        assert hasattr(strategy_pkg, "validate_strategy_decision")

    def test_contract_exports(self) -> None:
        assert hasattr(strategy_pkg, "StrategyEngine")
        assert hasattr(strategy_pkg, "StrategyRepository")
        assert hasattr(strategy_pkg, "StrategyValidator")
        assert hasattr(strategy_pkg, "StrategyIdentityProvider")
        assert hasattr(strategy_pkg, "select_strategy_for_investigation")
        assert hasattr(strategy_pkg, "get_strategy")
        assert hasattr(strategy_pkg, "upsert_strategy")

    def test_exception_exports(self) -> None:
        assert hasattr(strategy_pkg, "StrategyError")
        assert hasattr(strategy_pkg, "StrategyValidationError")
        assert hasattr(strategy_pkg, "StrategyIdentityError")
        assert hasattr(strategy_pkg, "StrategyCompositionError")
        assert hasattr(strategy_pkg, "StrategySelectionError")
        assert hasattr(strategy_pkg, "StrategyNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.assessment import assess
        from erie.execution import (
            complete_step,
            create_execution,
            start_step,
        )
        from erie.investigation import create_investigation
        from erie.planning import build_plan
        from erie.strategy import (
            evaluate_candidates,
            rank_candidates,
            select_strategy,
            validate,
        )
        from erie.strategy.models import StrategyCandidate
        from erie.workflow import attach_execution, create_workflow

        inv = create_investigation("integration-strategy")

        # Candidate 1: plan + assessment.
        plan_a = build_plan(inv)
        candidate_a = StrategyCandidate(
            candidate_id="candidate_a", plan=plan_a, assessment=assess(inv)
        )

        # Candidate 2: plan + workflow whose execution completed.
        plan_b = build_plan(inv)
        execution = create_execution(plan_b)
        for step in list(execution.steps):
            execution = start_step(execution, step.step_id)
            execution = complete_step(execution, step.step_id)
        workflow = attach_execution(create_workflow(plan_b), execution)
        candidate_b = StrategyCandidate(
            candidate_id="candidate_b", plan=plan_b, workflow=workflow
        )

        # Standalone evaluation + ranking.
        evaluations = evaluate_candidates((candidate_a, candidate_b))
        ranking = rank_candidates(evaluations)
        assert [entry.rank for entry in ranking.entries] == [1, 2]

        # Selection.
        strategy = select_strategy(inv, (candidate_a, candidate_b))
        assert strategy.decision is not None
        assert (
            strategy.decision.selected_candidate_id
            == ranking.entries[0].candidate_id
        )
        assert validate(strategy).valid
        assert strategy.summary.candidate_count == 2
        assert strategy.summary.selected_candidate_id is not None

        # Strategy never mutates the plans.
        assert len(plan_a.steps) > 0
        assert len(plan_b.steps) == len(execution.steps)
