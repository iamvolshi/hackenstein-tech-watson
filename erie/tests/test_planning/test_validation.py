"""Tests for planning validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning.identity import canonical_plan_id
from erie.planning.lifecycle import build_plan
from erie.planning.models import (
    Plan,
    PlanConstraint,
    PlanConstraintKind,
    PlanDependency,
    PlanDependencyKind,
    PlanIdentity,
    PlanObjective,
    PlanObjectiveKind,
    PlanStep,
    PlanSummary,
)
from erie.planning.validation import (
    ValidationIssue,
    ValidationResult,
    validate_dependencies,
    validate_plan,
    validate_plan_constraint,
    validate_plan_dependency,
    validate_plan_identity,
    validate_plan_objective,
    validate_plan_step,
    validate_plan_summary,
)


def _objective() -> PlanObjective:
    return PlanObjective(
        objective_id="objective_resolve_conflict",
        kind=PlanObjectiveKind.RESOLVE_CONFLICT,
    )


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
        identity = PlanIdentity(
            plan_id=canonical_plan_id("investigation_abc"),
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert validate_plan_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_plan_identity(None).valid

    def test_wrong_plan_id(self) -> None:
        identity = PlanIdentity(
            plan_id="plan_wrong",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        result = validate_plan_identity(identity)
        assert not result.valid
        assert any(i.code == "plan_id_mismatch" for i in result.issues)


class TestValidateObjective:
    def test_valid(self) -> None:
        assert validate_plan_objective(_objective()).valid

    def test_null(self) -> None:
        assert not validate_plan_objective(None).valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="objective_id is required"):
            PlanObjective(objective_id="", kind=PlanObjectiveKind.VERIFY_ENTITY)


class TestValidateDependency:
    def test_valid(self) -> None:
        dep = PlanDependency(
            dependency_id="d1",
            kind=PlanDependencyKind.REQUIRES,
            target_step_id="step_a",
        )
        assert validate_plan_dependency(dep).valid

    def test_null(self) -> None:
        assert not validate_plan_dependency(None).valid

    def test_empty_target_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="target_step_id is required"):
            PlanDependency(
                dependency_id="d1",
                kind=PlanDependencyKind.REQUIRES,
                target_step_id="",
            )


class TestValidateConstraint:
    def test_valid(self) -> None:
        constraint = PlanConstraint(
            constraint_id="c1",
            kind=PlanConstraintKind.CONFIDENCE_THRESHOLD,
            value=0.6,
        )
        assert validate_plan_constraint(constraint).valid

    def test_null(self) -> None:
        assert not validate_plan_constraint(None).valid

    def test_bad_value_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            PlanConstraint(
                constraint_id="c1",
                kind=PlanConstraintKind.CONFIDENCE_THRESHOLD,
                value=2.0,
            )


class TestValidateStep:
    def test_valid(self) -> None:
        step = PlanStep(
            step_id="step_1",
            objective=_objective(),
            rationale="because",
        )
        assert validate_plan_step(step).valid

    def test_null(self) -> None:
        assert not validate_plan_step(None).valid

    def test_empty_rationale_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="rationale is required"):
            PlanStep(step_id="s1", objective=_objective(), rationale="")


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = PlanSummary(plan_id="plan_1", step_count=2, ordered=True)
        assert validate_plan_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            PlanSummary(plan_id="p1", dependency_count=-1)


class TestValidateDependencies:
    def test_valid_plan(self) -> None:
        inv = create_investigation("case-deps")
        plan = build_plan(inv)
        assert validate_dependencies(plan).valid

    def test_null(self) -> None:
        assert not validate_dependencies(None).valid

    def test_unresolved_dependency(self) -> None:
        inv = create_investigation("case-unresolved")
        plan = build_plan(inv)
        step = PlanStep(
            step_id="step_orphan",
            objective=_objective(),
            rationale="orphan",
            dependencies=(
                PlanDependency(
                    dependency_id="dep_orphan",
                    kind=PlanDependencyKind.REQUIRES,
                    target_step_id="step_does_not_exist",
                ),
            ),
        )
        plan = Plan(
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            objectives=plan.objectives,
            steps=plan.steps + (step,),
            constraints=plan.constraints,
            summary=plan.summary,
        )
        result = validate_dependencies(plan)
        assert not result.valid
        assert any(i.code == "unresolved_dependency" for i in result.issues)

    def test_cycle_detected(self) -> None:
        inv = create_investigation("case-cycle")
        plan = build_plan(inv)
        a = PlanStep(
            step_id="step_a",
            objective=_objective(),
            rationale="a",
            dependencies=(
                PlanDependency(
                    dependency_id="dep_a",
                    kind=PlanDependencyKind.REQUIRES,
                    target_step_id="step_b",
                ),
            ),
        )
        b = PlanStep(
            step_id="step_b",
            objective=_objective(),
            rationale="b",
            dependencies=(
                PlanDependency(
                    dependency_id="dep_b",
                    kind=PlanDependencyKind.REQUIRES,
                    target_step_id="step_a",
                ),
            ),
        )
        plan = Plan(
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            objectives=(_objective(),),
            steps=(a, b),
            constraints=(),
            summary=PlanSummary(),
        )
        result = validate_dependencies(plan)
        assert not result.valid
        assert any(i.code == "dependency_cycle" for i in result.issues)


class TestValidatePlan:
    def test_valid_built_plan(self) -> None:
        inv = create_investigation("case-valid")
        plan = build_plan(inv)
        assert validate_plan(plan).valid

    def test_null(self) -> None:
        assert not validate_plan(None).valid

    def test_mismatched_plan_id(self) -> None:
        inv = create_investigation("case-mismatch")
        plan = Plan(
            plan_id="plan_wrong",
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        result = validate_plan(plan)
        assert not result.valid
        assert any(i.code == "plan_id_mismatch" for i in result.issues)

    def test_duplicate_step_ids(self) -> None:
        inv = create_investigation("case-dupe")
        cid = canonical_plan_id(inv.canonical_id)
        step = PlanStep(step_id="step_dup", objective=_objective(), rationale="x")
        plan = Plan(
            plan_id=cid,
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
            steps=(step, step),
        )
        result = validate_plan(plan)
        assert not result.valid
        assert any(i.code == "duplicate_step_id" for i in result.issues)
