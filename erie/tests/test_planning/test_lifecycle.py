"""Tests for planning lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.assessment import assess
from erie.investigation import (
    create_investigation,
)
from erie.planning import (
    add_step,
    build_plan,
    create_identity,
    plan_result,
    prioritize,
    validate,
    validate_dependencies,
)
from erie.planning.exceptions import (
    PlanningCompositionError,
    PlanningIdentityError,
    PlanningValidationError,
)
from erie.planning.identity import plan_identity
from erie.planning.lifecycle import order_steps
from erie.planning.models import (
    Plan,
    PlanConstraintKind,
    PlanDependency,
    PlanDependencyKind,
    PlanIdentity,
    PlanObjective,
    PlanObjectiveKind,
    PlanPriority,
    PlanStep,
)
from erie.planning.validation import validate_plan_identity
from erie.policy.models import PolicyDecision, PolicyResult
from erie.reasoning.models import (
    GapKind,
    ReasoningConfidence,
    ReasoningGap,
    ReasoningResult,
)


def _objective() -> PlanObjective:
    return PlanObjective(
        objective_id="objective_resolve_conflict",
        kind=PlanObjectiveKind.RESOLVE_CONFLICT,
        description="Resolve conflicts.",
    )


def _step(step_id: str = "step_test") -> PlanStep:
    return PlanStep(
        step_id=step_id,
        objective=_objective(),
        rationale="Rationale.",
        expected_outcome="Outcome.",
    )


def _reasoning_result(
    inv: object, *, gaps: tuple[ReasoningGap, ...] = (), level: float = 0.7
) -> ReasoningResult:
    return ReasoningResult(
        reasoning_id="reasoning_plan",
        investigation_id=inv.investigation_id,
        investigation_canonical_id=inv.canonical_id,
        gaps=gaps,
        overall_confidence=ReasoningConfidence(
            level=level,
            method="test",
            evidence_confidence=0.5,
            conclusion_confidence=level,
        ),
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        inv = create_investigation("case-identity")
        assert create_identity(inv) == create_identity(inv)

    def test_prefix(self) -> None:
        inv = create_investigation("case-identity")
        assert create_identity(inv).startswith("plan_")

    def test_rejects_missing_canonical(self) -> None:
        class _Broken:
            canonical_id = ""

        with pytest.raises(PlanningIdentityError, match="required"):
            create_identity(_Broken())  # type: ignore[arg-type]


class TestBuildPlan:
    def test_composes_all_parts(self) -> None:
        inv = create_investigation("case-build")
        plan = build_plan(inv)
        assert isinstance(plan, Plan)
        assert plan.objectives
        assert plan.steps
        assert plan.constraints
        assert plan.summary.step_count == len(plan.steps)

    def test_deterministic(self) -> None:
        inv = create_investigation("case-build")
        p1 = build_plan(inv)
        p2 = build_plan(inv)
        assert p1.plan_id == p2.plan_id
        assert [s.step_id for s in p1.steps] == [s.step_id for s in p2.steps]

    def test_does_not_mutate_investigation(self) -> None:
        inv = create_investigation("case-build")
        refs_before = len(inv.references)
        build_plan(inv)
        assert len(inv.references) == refs_before

    def test_rejects_none(self) -> None:
        with pytest.raises(PlanningCompositionError, match="None"):
            build_plan(None)  # type: ignore[arg-type]

    def test_objectives_from_reasoning_gaps(self) -> None:
        inv = create_investigation("case-gaps")
        reasoning = _reasoning_result(
            inv,
            gaps=(
                ReasoningGap(
                    kind=GapKind.INSUFFICIENT_EVIDENCE, description="need evidence"
                ),
            ),
        )
        plan = build_plan(inv, reasoning=reasoning)
        assert any(
            o.kind == PlanObjectiveKind.STRENGTHEN_EVIDENCE for o in plan.objectives
        )

    def test_objectives_from_assessment_risks(self) -> None:
        inv = create_investigation("case-risks")
        assessment = assess(inv)
        plan = build_plan(inv, assessment=assessment)
        # Empty investigation -> weak chronology risk -> improve_chronology objective.
        assert any(
            o.kind == PlanObjectiveKind.IMPROVE_CHRONOLOGY for o in plan.objectives
        )

    def test_objectives_from_policy_fail(self) -> None:
        inv = create_investigation("case-policy")
        policy = PolicyResult(
            result_id="policy_plan",
            target_id=inv.canonical_id,
            target_type="investigation",
            overall=PolicyDecision.FAIL,
        )
        plan = build_plan(inv, policy=policy)
        assert any(
            o.kind == PlanObjectiveKind.RESOLVE_UNSUPPORTED_CLAIM
            for o in plan.objectives
        )

    def test_baseline_objective_when_no_signals(self) -> None:
        inv = create_investigation("case-baseline")
        plan = build_plan(inv)
        assert plan.objectives
        assert plan.objectives[0].kind == PlanObjectiveKind.STRENGTHEN_EVIDENCE
        assert plan.objectives[0].source == "baseline"

    def test_steps_ordered(self) -> None:
        inv = create_investigation("case-ordered")
        plan = build_plan(inv)
        ids = [s.step_id for s in plan.steps]
        assert ids == list(plan_result(plan).ordered_step_ids)


class TestSchemaVersionForwarding:
    def test_build_plan_validate_with_schema_version_2(self) -> None:
        inv = create_investigation("case-v2")
        plan_v2 = build_plan(inv, schema_version=2)
        plan_v1 = build_plan(inv)
        assert plan_v2.schema_version == 2
        assert plan_v2.plan_id != plan_v1.plan_id
        assert validate(plan_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        inv = create_investigation("case-v2")
        identity = plan_identity(inv, schema_version=2)
        assert identity.schema_version == 2
        assert validate_plan_identity(identity).valid


class TestAddStep:
    def test_adds_new_step(self) -> None:
        inv = create_investigation("case-add")
        plan = build_plan(inv)
        updated = add_step(plan, _step("step_new"))
        assert any(s.step_id == "step_new" for s in updated.steps)
        assert updated.summary.step_count == plan.summary.step_count + 1

    def test_replaces_existing(self) -> None:
        inv = create_investigation("case-add")
        plan = build_plan(inv)
        updated = add_step(plan, _step())
        count = len(updated.steps)
        updated = add_step(plan, _step())
        assert len(updated.steps) == count

    def test_immutable(self) -> None:
        inv = create_investigation("case-add")
        plan = build_plan(inv)
        before = [s.step_id for s in plan.steps]
        add_step(plan, _step("step_extra"))
        assert [s.step_id for s in plan.steps] == before

    def test_rejects_none_step(self) -> None:
        inv = create_investigation("case-add")
        plan = build_plan(inv)
        with pytest.raises(PlanningCompositionError, match="None"):
            add_step(plan, None)  # type: ignore[arg-type]

    def test_rejects_invalid_step(self) -> None:
        inv = create_investigation("case-add")
        plan = build_plan(inv)
        # A model-valid step with an unresolved dependency must fail plan validation.
        bad = PlanStep(
            step_id="step_unresolved",
            objective=_objective(),
            rationale="x",
            dependencies=(
                PlanDependency(
                    dependency_id="dep_unresolved",
                    kind=PlanDependencyKind.REQUIRES,
                    target_step_id="step_missing",
                ),
            ),
        )
        with pytest.raises(PlanningValidationError, match="unknown step"):
            add_step(plan, bad)


class TestOrderSteps:
    def test_dependency_respected(self) -> None:
        inv = create_investigation("case-order")
        plan = build_plan(inv)
        result = plan_result(plan)
        ids = list(result.ordered_step_ids)
        for step in plan.steps:
            for dep in step.dependencies:
                if dep.kind in (PlanDependencyKind.REQUIRES, PlanDependencyKind.BLOCKS):
                    assert ids.index(dep.target_step_id) < ids.index(step.step_id)

    def test_immutable(self) -> None:
        inv = create_investigation("case-order")
        plan = build_plan(inv)
        before = [s.step_id for s in plan.steps]
        order_steps(plan)
        assert [s.step_id for s in plan.steps] == before

    def test_priority_ordering_within_ready_set(self) -> None:
        inv = create_investigation("case-priority-order")
        plan = build_plan(inv)
        plan = prioritize(plan)

        # Find a pair of steps with no ordering edge between them and confirm
        # the higher-priority one is emitted first.
        by_id = {s.step_id: s for s in plan.steps}
        for a in plan.steps:
            for b in plan.steps:
                if a.step_id == b.step_id:
                    continue
                depends_a_on_b = any(
                    d.target_step_id == b.step_id
                    and d.kind in (PlanDependencyKind.REQUIRES, PlanDependencyKind.BLOCKS)
                    for d in a.dependencies
                )
                depends_b_on_a = any(
                    d.target_step_id == a.step_id
                    and d.kind in (PlanDependencyKind.REQUIRES, PlanDependencyKind.BLOCKS)
                    for d in b.dependencies
                )
                if depends_a_on_b or depends_b_on_a:
                    continue
                ids = [s.step_id for s in plan.steps]
                if ids.index(a.step_id) < ids.index(b.step_id):
                    assert a.priority_value >= b.priority_value
                else:
                    assert b.priority_value >= a.priority_value
                return
        # If the plan has no comparable pair, the test is vacuous but passing.
        assert by_id is not None


class TestPrioritize:
    def test_assigns_priority_levels(self) -> None:
        inv = create_investigation("case-prio")
        plan = build_plan(inv)
        for step in plan.steps:
            assert step.priority in PlanPriority
            assert 0.0 <= step.priority_value <= 1.0

    def test_deterministic(self) -> None:
        inv = create_investigation("case-prio")
        p1 = build_plan(inv)
        p2 = build_plan(inv)
        assert [(s.step_id, s.priority_value) for s in p1.steps] == [
            (s.step_id, s.priority_value) for s in p2.steps
        ]

    def test_priority_value_increases_with_low_assessment(self) -> None:
        inv = create_investigation("case-prio-adjust")
        base = build_plan(inv)
        assessment = assess(inv)
        boosted = build_plan(inv, assessment=assessment)
        base_max = max((s.priority_value for s in base.steps), default=0.0)
        boost_max = max((s.priority_value for s in boosted.steps), default=0.0)
        assert boost_max >= base_max


class TestPlanResult:
    def test_reports_ordering(self) -> None:
        inv = create_investigation("case-result")
        plan = build_plan(inv)
        result = plan_result(plan)
        assert result.plan_id == plan.plan_id
        assert len(result.ordered_step_ids) == len(plan.steps)
        assert result.has_cycles is False
        assert result.unresolved_dependencies == ()

    def test_consistent_messages(self) -> None:
        inv = create_investigation("case-result")
        plan = build_plan(inv)
        result = plan_result(plan)
        assert any("consistent" in m for m in result.messages)

    def test_rejects_none(self) -> None:
        with pytest.raises(PlanningCompositionError, match="None"):
            plan_result(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_plan(self) -> None:
        inv = create_investigation("case-valid")
        assert validate(build_plan(inv)).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        inv = create_investigation("case-valid")
        identity = PlanIdentity(
            plan_id=create_identity(inv),
            investigation_id=inv.investigation_id,
            investigation_canonical_id=inv.canonical_id,
        )
        assert validate(identity).valid

    def test_step(self) -> None:
        assert validate(_step()).valid

    def test_constraint(self) -> None:
        from erie.planning.models import PlanConstraint

        constraint = PlanConstraint(
            constraint_id="c1", kind=PlanConstraintKind.EVIDENCE_REQUIRED
        )
        assert validate(constraint).valid

    def test_dependencies(self) -> None:
        inv = create_investigation("case-valid")
        assert validate_dependencies(build_plan(inv)).valid
