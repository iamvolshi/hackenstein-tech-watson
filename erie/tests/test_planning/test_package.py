"""Tests for the planning package — exports and integration."""

from __future__ import annotations

import erie.planning as planning_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(planning_pkg, "PlanIdentity")
        assert hasattr(planning_pkg, "canonical_plan_id")
        assert hasattr(planning_pkg, "plan_identity")
        assert hasattr(planning_pkg, "is_plan_id")
        assert hasattr(planning_pkg, "PLAN_PREFIX")
        assert hasattr(planning_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(planning_pkg, "Plan")
        assert hasattr(planning_pkg, "PlanStep")
        assert hasattr(planning_pkg, "PlanObjective")
        assert hasattr(planning_pkg, "PlanObjectiveKind")
        assert hasattr(planning_pkg, "PlanDependency")
        assert hasattr(planning_pkg, "PlanDependencyKind")
        assert hasattr(planning_pkg, "PlanConstraint")
        assert hasattr(planning_pkg, "PlanConstraintKind")
        assert hasattr(planning_pkg, "PlanPriority")
        assert hasattr(planning_pkg, "PlanSummary")
        assert hasattr(planning_pkg, "PlanResult")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(planning_pkg, "build_plan")
        assert hasattr(planning_pkg, "add_step")
        assert hasattr(planning_pkg, "order_steps")
        assert hasattr(planning_pkg, "prioritize")
        assert hasattr(planning_pkg, "create_identity")
        assert hasattr(planning_pkg, "plan_result")
        assert hasattr(planning_pkg, "validate_dependencies")
        assert hasattr(planning_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(planning_pkg, "ValidationIssue")
        assert hasattr(planning_pkg, "ValidationResult")
        assert hasattr(planning_pkg, "validate_plan")
        assert hasattr(planning_pkg, "validate_plan_step")
        assert hasattr(planning_pkg, "validate_plan_dependency")
        assert hasattr(planning_pkg, "validate_plan_constraint")

    def test_contract_exports(self) -> None:
        assert hasattr(planning_pkg, "PlanningEngine")
        assert hasattr(planning_pkg, "PlanRepository")
        assert hasattr(planning_pkg, "PlanValidator")
        assert hasattr(planning_pkg, "PlanIdentityProvider")
        assert hasattr(planning_pkg, "build_plan_for_investigation")
        assert hasattr(planning_pkg, "get_plan")
        assert hasattr(planning_pkg, "upsert_plan")

    def test_exception_exports(self) -> None:
        assert hasattr(planning_pkg, "PlanningError")
        assert hasattr(planning_pkg, "PlanningValidationError")
        assert hasattr(planning_pkg, "PlanningIdentityError")
        assert hasattr(planning_pkg, "PlanningCompositionError")
        assert hasattr(planning_pkg, "PlanningOrderError")
        assert hasattr(planning_pkg, "PlanningDependencyError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.assessment import assess
        from erie.investigation import (
            attach_claim,
            attach_evidence,
            create_investigation,
        )
        from erie.planning import (
            add_step,
            build_plan,
            plan_result,
            prioritize,
            validate,
            validate_dependencies,
        )
        from erie.planning.models import (
            PlanObjective,
            PlanObjectiveKind,
            PlanStep,
        )
        from erie.reasoning.models import (
            GapKind,
            ReasoningConfidence,
            ReasoningGap,
            ReasoningResult,
        )

        inv = create_investigation("integration-planning")
        inv = attach_evidence(inv, evidence_id="ev-1", description="doc")
        inv = attach_claim(inv, claim_id="cl-1", description="claim")

        reasoning = ReasoningResult(
            reasoning_id="reasoning_integration",
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
            gaps=(
                ReasoningGap(
                    kind=GapKind.INSUFFICIENT_EVIDENCE, description="more evidence"
                ),
            ),
            overall_confidence=ReasoningConfidence(
                level=0.7,
                method="test",
                evidence_confidence=0.5,
                conclusion_confidence=0.7,
            ),
        )
        assessment = assess(inv, reasoning=reasoning)

        plan = build_plan(inv, reasoning=reasoning, assessment=assessment)

        assert len(plan.steps) >= 1
        assert plan.summary.step_count == len(plan.steps)
        assert plan.summary.ordered

        # Deterministic priorities, then an explicit add.
        plan = prioritize(plan)
        extra_objective = PlanObjective(
            objective_id="objective_verify_entity",
            kind=PlanObjectiveKind.VERIFY_ENTITY,
        )
        extra = PlanStep(
            step_id="step_verify_entity_manual",
            objective=extra_objective,
            rationale="Manual verification.",
            expected_outcome="Entity verified.",
        )
        plan = add_step(plan, extra)
        assert any(s.step_id == "step_verify_entity_manual" for s in plan.steps)

        result = plan_result(plan)
        assert result.ordered_step_ids
        assert result.has_cycles is False

        assert validate(plan).valid
        assert validate_dependencies(plan).valid

        # Planning never executes and never mutates inputs.
        assert len(inv.references) == 2
