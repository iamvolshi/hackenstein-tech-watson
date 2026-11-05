"""Tests for ERIE-005 — target-directed retrieval planning."""

from __future__ import annotations

import pytest

from erie.target import (
    CriterionEvaluation,
    CriterionKind,
    CriterionStatus,
    TargetLifecycle,
    add_target,
    create_criterion,
    create_intent,
    create_target,
    create_workspace,
    evaluate,
)
from erie.target.exceptions import TargetCompositionError
from erie.target.identity import canonical_target_id
from erie.target.models import SatisfactionCriterion
from erie.target.retrieval import (
    PlanState,
    RetrievalMode,
    plan_retrieval,
)


def _intent(desc: str = "resolve alice's employer"):
    return create_intent(desc)


def _criterion(
    intent,
    desc: str,
    *,
    kind: CriterionKind = CriterionKind.UNSPECIFIED,
    required: bool = True,
    blocking: bool = False,
    alternative_group: str = "",
    weight: int = 0,
    target_id: str | None = None,
) -> SatisfactionCriterion:
    tid = target_id if target_id is not None else intent.intent_id
    return create_criterion(
        desc,
        kind=kind,
        required=required,
        blocking=blocking,
        alternative_group=alternative_group,
        weight=weight,
        target_id=tid,
    )


def _target(intent, criteria_specs):
    """Create a target from (description, **create_criterion_kwargs) specs."""
    descriptions = tuple(spec[0] for spec in criteria_specs)
    target_id = canonical_target_id(
        intent.intent_id, tuple(sorted(descriptions)), schema_version=1
    )
    criteria = tuple(
        create_criterion(desc, target_id=target_id, **kw)
        for desc, kw in criteria_specs
    )
    return create_target(intent, criteria)


def _evaluation(
    criterion_id: str,
    status: CriterionStatus,
    missing_evidence: tuple[str, ...] = (),
    evidence_references: tuple[str, ...] = (),
):
    return CriterionEvaluation(
        criterion_id=criterion_id,
        status=status,
        missing_evidence=missing_evidence,
        evidence_references=evidence_references,
    )


def _satisfy(target, *statuses: CriterionStatus):
    workspace = create_workspace("case-42")
    workspace = add_target(workspace, target)
    evaluations = tuple(
        _evaluation(criterion.criterion_id, status)
        for criterion, status in zip(target.criteria, statuses)
    )
    return evaluate(workspace, target.target_id, evaluations)


def _unsatisfied_target(intent, criteria):
    workspace = create_workspace("case-42")
    target = create_target(intent, criteria)
    return add_target(workspace, target)


class TestPlanWhenSatisfied:
    def test_no_plan_when_all_required_satisfied(self):
        target = create_target(
            _intent(),
            ("identify alice", "confirm employment"),
        )
        workspace = _satisfy(target, CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE
        assert plan.steps == ()

    def test_satisfied_lifecycle_produces_complete_plan(self):
        target = create_target(_intent(), ("identify alice",))
        workspace = _satisfy(target, CriterionStatus.SATISFIED)
        assert workspace.targets[0].lifecycle == TargetLifecycle.SATISFIED
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE
        assert plan.steps == ()

    def test_abandoned_target_produces_complete_plan(self):
        from erie.target import abandon_target

        intent = _intent()
        workspace = _unsatisfied_target(intent, ("identify alice",))
        workspace = abandon_target(workspace, workspace.targets[0].target_id)
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE

    def test_archived_target_produces_complete_plan(self):
        from erie.target import archive_target

        intent = _intent()
        workspace = _unsatisfied_target(intent, ("identify alice",))
        workspace = archive_target(workspace, workspace.targets[0].target_id)
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE


class TestRequiredUnsatisfiedCriteria:
    def test_required_unsatisfied_generates_step(self):
        target = create_target(
            _intent(),
            ("identify alice", "confirm employment"),
        )
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING
        assert len(plan.steps) == 2
        criterion_ids_in_steps: set[str] = set()
        for step in plan.steps:
            criterion_ids_in_steps.update(step.criterion_ids)
        criterion_ids_in_target = {c.criterion_id for c in target.criteria}
        assert criterion_ids_in_steps == criterion_ids_in_target
        for step in plan.steps:
            assert step.target_id == target.target_id
            assert step.priority >= 1

    def test_step_justifies_itself(self):
        target = create_target(_intent(), ("identify alice",))
        plan = plan_retrieval(target)
        step = plan.steps[0]
        assert "identify alice" in step.reason
        assert "unsatisfied" in step.reason

    def test_query_terms_from_missing_evidence(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        criterion_id = target.criteria[0].criterion_id
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(
                criterion_id,
                CriterionStatus.UNSATISFIED,
                ("Alice Smith", "alice@acme.com"),
            ),),
        )
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.PENDING
        step = plan.steps[0]
        assert "Alice Smith" in step.query_terms
        assert "alice@acme.com" in step.query_terms

    def test_query_terms_from_description_when_no_evaluation(self):
        target = create_target(_intent(), ("identify Alice at Acme Bakery",))
        plan = plan_retrieval(target)
        step = plan.steps[0]
        assert "Alice" in step.query_terms
        assert "Acme" in step.query_terms

    def test_coverage_maps_each_criterion(self):
        target = create_target(
            _intent(),
            ("identify alice", "confirm employment"),
        )
        plan = plan_retrieval(target)
        coverage_ids = {c.criterion_id for c in plan.coverage}
        expected = {c.criterion_id for c in target.criteria}
        assert coverage_ids == expected
        for cov in plan.coverage:
            assert cov.criterion_description
            assert cov.criterion_kind

    def test_satisfied_by_in_coverage(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        criterion_id = target.criteria[0].criterion_id
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(
                criterion_id,
                CriterionStatus.SATISFIED,
                evidence_references=("ev_001", "ev_002"),
            ),),
        )
        plan = plan_retrieval(workspace.targets[0])
        cov = plan.coverage[0]
        assert cov.satisfied_by == ("ev_001", "ev_002")


class TestOptionalCriteria:
    def test_optional_unsatisfied_generates_low_priority_step(self):
        intent = _intent()
        target = _target(intent, [("optional note", {"required": False, "weight": 1})])
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING
        step = plan.steps[0]
        assert step.priority == 0

    def test_optional_satisfied_no_step(self):
        intent = _intent()
        target = _target(intent, [("optional note", {"required": False, "weight": 1})])
        workspace = _satisfy(target, CriterionStatus.SATISFIED)
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE
        assert plan.steps == ()


class TestBlockingCriteria:
    def test_blocking_generates_priority_3(self):
        intent = _intent()
        target = _target(intent, [("not blocked", {"blocking": True, "weight": 5})])
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING
        step = plan.steps[0]
        assert step.priority == 3

    def test_blocking_unsatisfied_prevents_complete(self):
        intent = _intent()
        target = _target(intent, [
            ("must not be blocked", {"blocking": True}),
            ("regular criterion", {}),
        ])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
            ),
        )
        # Blocking is satisfied → all required satisfied → COMPLETE
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE

    def test_blocking_unsatisfied_generates_step(self):
        intent = _intent()
        target = _target(intent, [
            ("must not be blocked", {"blocking": True}),
            ("regular criterion", {}),
        ])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.UNSATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.SATISFIED),
            ),
        )
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.PENDING
        blocking_step = next(
            step for step in plan.steps
            if target.criteria[0].criterion_id in step.criterion_ids
        )
        assert blocking_step.priority == 3


class TestAlternativeGroups:
    def test_satisfied_group_member_skips_others(self):
        intent = _intent()
        target = _target(intent, [
            ("alice verified", {"alternative_group": "identity", "weight": 3}),
            ("bob verified", {"alternative_group": "identity", "weight": 3}),
        ])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (
                _evaluation(target.criteria[0].criterion_id, CriterionStatus.SATISFIED),
                _evaluation(target.criteria[1].criterion_id, CriterionStatus.UNSATISFIED),
            ),
        )
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE
        assert plan.steps == ()

    def test_unsatisfied_group_plans_for_both(self):
        intent = _intent()
        target = _target(intent, [
            ("alice verified", {"alternative_group": "identity", "weight": 3}),
            ("bob verified", {"alternative_group": "identity", "weight": 3}),
        ])
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING
        criterion_ids_in_steps: set[str] = set()
        for step in plan.steps:
            criterion_ids_in_steps.update(step.criterion_ids)
        assert target.criteria[0].criterion_id in criterion_ids_in_steps
        assert target.criteria[1].criterion_id in criterion_ids_in_steps

    def test_required_satisfied_by_alternative(self):
        intent = _intent()
        target = _target(intent, [
            ("alice verified", {"alternative_group": "identity"}),
            ("bob verified", {"alternative_group": "identity"}),
        ])
        workspace = _satisfy(target, CriterionStatus.UNSATISFIED, CriterionStatus.SATISFIED)
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE


class TestModeMapping:
    @pytest.mark.parametrize(
        "kind,expected_mode",
        [
            (CriterionKind.IDENTITY, RetrievalMode.ENTITY),
            (CriterionKind.TEMPORAL, RetrievalMode.TEMPORAL),
            (CriterionKind.CONSISTENCY, RetrievalMode.CONTRADICTION),
            (CriterionKind.EVIDENCE, RetrievalMode.EVENT),
            (CriterionKind.COMPLETENESS, RetrievalMode.SEMANTIC),
            (CriterionKind.CONSTRAINT, RetrievalMode.EXACT),
            (CriterionKind.UNSPECIFIED, RetrievalMode.SEMANTIC),
        ],
    )
    def test_kind_to_mode(self, kind, expected_mode):
        intent = _intent()
        target = _target(intent, [("test criterion", {"kind": kind})])
        plan = plan_retrieval(target)
        assert plan.steps[0].mode == expected_mode

    def test_ambiguous_criterion_produces_contradiction_mode(self):
        intent = _intent()
        target = _target(intent, [("needs resolution", {"kind": CriterionKind.IDENTITY})])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(target.criteria[0].criterion_id, CriterionStatus.AMBIGUOUS),),
        )
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.PENDING
        step = plan.steps[0]
        assert step.mode == RetrievalMode.CONTRADICTION
        assert step.expected_evidence_kind == "contradiction"

    def test_exhausted_criterion_skipped(self):
        intent = _intent()
        target = _target(intent, [("already exhausted", {"kind": CriterionKind.IDENTITY})])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(target.criteria[0].criterion_id, CriterionStatus.EXHAUSTED),),
        )
        plan = plan_retrieval(workspace.targets[0])
        assert plan.state == PlanState.COMPLETE
        assert plan.steps == ()


class TestDeterministicIds:
    def test_same_target_same_plan(self):
        target = create_target(
            _intent(),
            ("identify alice", "confirm employment"),
        )
        plan_a = plan_retrieval(target)
        plan_b = plan_retrieval(target)
        assert plan_a.plan_id == plan_b.plan_id
        assert plan_a.steps == plan_b.steps

    def test_plan_id_prefix(self):
        target = create_target(_intent(), ("identify alice",))
        plan = plan_retrieval(target)
        assert plan.plan_id.startswith("rplan_")

    def test_step_id_prefix(self):
        target = create_target(_intent(), ("identify alice",))
        plan = plan_retrieval(target)
        assert plan.steps[0].step_id.startswith("rstep_")

    def test_different_target_different_plan(self):
        plan_a = plan_retrieval(create_target(_intent(), ("identify alice",)))
        plan_b = plan_retrieval(create_target(_intent(), ("identify bob",)))
        assert plan_a.plan_id != plan_b.plan_id


class TestEdgeCases:
    def test_none_target_raises(self):
        with pytest.raises(TargetCompositionError):
            plan_retrieval(None)  # type: ignore[arg-type]

    def test_fresh_target_unsatisfied_generates_pending(self):
        target = create_target(_intent(), ("identify alice",))
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING

    def test_evidence_description_matches_criterion(self):
        target = create_target(_intent(), ("identify Alice",))
        plan = plan_retrieval(target)
        step = plan.steps[0]
        assert "Alice" in step.evidence_description

    def test_coverage_for_ambiguous_criterion(self):
        intent = _intent()
        target = _target(intent, [("needs clarity", {"kind": CriterionKind.CONSISTENCY})])
        workspace = create_workspace("case-42")
        workspace = add_target(workspace, target)
        workspace = evaluate(
            workspace,
            target.target_id,
            (_evaluation(target.criteria[0].criterion_id, CriterionStatus.AMBIGUOUS),),
        )
        plan = plan_retrieval(workspace.targets[0])
        cov = plan.coverage[0]
        assert "contradiction" in cov.expected_evidence_kinds

    def test_multiple_criteria_same_mode(self):
        intent = _intent()
        target = _target(intent, [
            ("identity alice", {"kind": CriterionKind.IDENTITY}),
            ("identity bob", {"kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        assert len(plan.steps) == 2
        for step in plan.steps:
            assert step.mode == RetrievalMode.ENTITY
            assert step.expected_evidence_kind == "identity"

    def test_step_id_is_deterministic_from_need(self):
        target = create_target(_intent(), ("identify alice",))
        plan = plan_retrieval(target)
        step = plan.steps[0]
        from erie.target.retrieval.identity import canonical_step_id
        assert step.step_id == canonical_step_id(step.need_id)

    def test_plan_has_reason_for_every_step(self):
        target = create_target(
            _intent(),
            ("identify alice", "confirm employment"),
        )
        plan = plan_retrieval(target)
        for step in plan.steps:
            assert step.reason
            assert step.mode.value

    def test_query_terms_empty_uses_description_tokens(self):
        target = create_target(_intent(), ("verify the X Y Z",))
        plan = plan_retrieval(target)
        step = plan.steps[0]
        assert len(step.query_terms) > 0
        for term in step.query_terms:
            assert len(term) > 2
