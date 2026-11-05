"""Tests for ERIE-007 — evidence sufficiency evaluation."""

from __future__ import annotations

from erie.target import (
    CriterionEvaluation,
    CriterionKind,
    CriterionStatus,
    create_criterion,
    create_intent,
    create_target,
)
from erie.target.identity import canonical_target_id
from erie.target.retrieval import (
    SufficiencyOverallState,
    SufficiencyState,
    bind_evidence_to_criteria,
    canonical_report_id,
    canonical_sufficiency_id,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    plan_retrieval,
)
from erie.target.retrieval.adapter import RetrievalError
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.identity import (
    REPORT_PREFIX,
    SUFFICIENCY_PREFIX,
    canonical_candidate_id,
)
from erie.target.retrieval.models import RetrievalMode, RetrievalPlan, RetrievalStep

# ─── helpers ────────────────────────────────────────────────────────────


def _intent(desc: str = "resolve alice's employer"):
    return create_intent(desc)


def _eval(cid: str, status: CriterionStatus, missing=(), refs=()):
    return CriterionEvaluation(
        criterion_id=cid,
        status=status,
        missing_evidence=tuple(missing),
        evidence_references=tuple(refs),
    )


def _target(intent, criteria_specs):
    """Create a target from (description, **create_criterion_kwargs) specs.

    Computes the deterministic target_id from the intent + descriptions,
    then creates each criterion with the correct target_id so that
    create_target accepts them.
    """
    descriptions = tuple(spec[0] for spec in criteria_specs)
    target_id = canonical_target_id(
        intent.intent_id, tuple(sorted(descriptions)), schema_version=1
    )
    criteria = tuple(
        create_criterion(desc, target_id=target_id, **kw)
        for desc, kw in criteria_specs
    )
    return create_target(intent, criteria)

class _Adapter:
    """Adapter that returns predetermined candidates per step_id."""

    def __init__(self, table=None, fail_on=None):
        self._table = table or {}
        self._fail_on = set(fail_on or [])

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if step.step_id in self._fail_on:
            raise RetrievalError("simulated failure")
        items = self._table.get(step.step_id, [])
        return [
            EvidenceCandidate(
                candidate_id=canonical_candidate_id(
                    step.step_id,
                    item["source"],
                    item["content"],
                ),
                target_id=step.target_id,
                plan_id=step.plan_id,
                step_id=step.step_id,
                source_reference=item["source"],
                content_reference=item["content"],
                excerpt=item.get("excerpt", ""),
                evidence_kind=step.expected_evidence_kind,
                retrieval_mode=step.mode.value,
                matched_terms=step.query_terms,
                provenance=item.get("provenance", "no-assertion"),
                metadata={
                    **{"asserts": f"{item['content']} (fixture assertion)"},
                    **item.get("metadata", {}),
                },
            )
            for item in items
        ]


def _table(plan, *specs):
    """Build a {step_id: [items]} dict from (criterion_index, items) pairs."""
    table = {}
    for idx, items in specs:
        table[plan.steps[idx].step_id] = items
    return table


def _run(target, plan, adapter):
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    return run, bindings


def _suffice(target, plan, run, bindings):
    return evaluate_evidence_sufficiency(target, plan, run, bindings)


# ─── tests ──────────────────────────────────────────────────────────────


class TestNoBindings:
    def test_no_bindings_insufficient(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        run, bindings = _run(target, plan, _Adapter({}))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.INSUFFICIENT

    def test_empty_run_empty_or_incomplete(self):
        intent = _intent()
        target = create_target(intent, ("criterion a",))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(plan, _Adapter({}))
        bindings = bind_evidence_to_criteria(plan, run)
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state in (
            SufficiencyOverallState.EMPTY,
            SufficiencyOverallState.INCOMPLETE,
        )


class TestSufficientEvidence:
    def test_sufficient_with_disambiguation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice Smith",
             "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev = report.criterion_evaluations[0]
        assert ev.state == SufficiencyState.SUFFICIENT
        # Optional-only target, all sufficient → COMPLETE
        assert report.overall_state == SufficiencyOverallState.COMPLETE

    def test_sufficient_required_criterion(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice",
                   "metadata": {"disambiguated": True}}]),
            (1, [{"source": "doc", "content": "employee record"}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev0 = report.criterion_evaluations[0]
        ev1 = report.criterion_evaluations[1]
        assert ev0.state == SufficiencyState.SUFFICIENT
        assert ev1.state == SufficiencyState.SUFFICIENT
        assert report.overall_state == SufficiencyOverallState.COMPLETE


class TestInsufficientEvidence:
    def test_required_unsatisfied_no_candidates(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        run, bindings = _run(target, plan, _Adapter({}))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.INCOMPLETE
        for ev in report.criterion_evaluations:
            assert ev.state == SufficiencyState.INSUFFICIENT


class TestContradiction:
    def test_contradictory_candidate(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradicts claim",
             "metadata": {"contradicts": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.CONTRADICTORY
        assert report.overall_state == SufficiencyOverallState.CONTRADICTORY
        assert report.criterion_evaluations[0].supporting_candidate_ids == ()

    def test_contradiction_dominates_support(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc1", "content": "supporting",
             "metadata": {"disambiguated": True, "asserts": ""}},
            {"source": "doc2", "content": "contradicts",
             "metadata": {"contradicts": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.CONTRADICTORY
        assert report.criterion_evaluations[0].supporting_candidate_ids == ()


    def test_contradiction_preserves_only_explicit_positive_support(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {
                "source": "doc1",
                "content": "asserted ownership",
                "metadata": {"asserts": "Alice owns the property."},
            },
            {
                "source": "doc2",
                "content": "contradiction",
                "metadata": {"contradicts": True},
            },
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev = report.criterion_evaluations[0]

        assert ev.state == SufficiencyState.CONTRADICTORY
        assert ev.supporting_candidate_ids == (ev.candidate_ids[0],)
        assert ev.contradicting_candidate_ids == (ev.candidate_ids[1],)


class TestStaleEvidence:
    def test_stale_candidate_for_temporal(self):
        intent = _intent()
        target = _target(intent, [(
            "verify currentness",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "old data",
             "metadata": {"stale": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.STALE
        assert report.overall_state == SufficiencyOverallState.STALE

    def test_stale_does_not_affect_non_temporal(self):
        intent = _intent()
        target = _target(intent, [(
            "identity check",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice",
             "metadata": {"disambiguated": True, "stale": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        # Stale doesn't apply to identity → sufficient
        assert report.criterion_evaluations[0].state == SufficiencyState.SUFFICIENT


class TestAmbiguity:
    def test_ambiguous_candidate(self):
        intent = _intent()
        target = create_target(intent, ("determine status",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "unclear",
             "metadata": {"ambiguous": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.AMBIGUOUS


class TestMissingDiscriminator:
    def test_identity_criterion_missing_disambiguation(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"asserts": ""}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.criterion_evaluations[0].state == SufficiencyState.MISSING_DISCRIMINATOR
        assert report.criterion_evaluations[0].supporting_candidate_ids == ()


    def test_asserted_identity_without_discriminator_is_partial_support(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {
                "source": "db",
                "content": "Alice",
                "metadata": {"asserts": "Alice is the identified person."},
            },
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev = report.criterion_evaluations[0]

        assert ev.state == SufficiencyState.MISSING_DISCRIMINATOR
        assert ev.supporting_candidate_ids == ev.candidate_ids

    def test_alternative_group_missing_discriminator(self):
        intent = _intent()
        target = _target(intent, [
            ("alice", {"kind": CriterionKind.IDENTITY, "alternative_group": "identity"}),
            ("bob", {"kind": CriterionKind.IDENTITY, "alternative_group": "identity"}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "db", "content": "Bob"}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        for ev in report.criterion_evaluations:
            assert ev.state == SufficiencyState.MISSING_DISCRIMINATOR


class TestOptionalCriteria:
    def test_optional_insufficient_does_not_make_incomplete_when_required_ok(self):
        intent = _intent()
        target = _target(intent, [
            ("required", {}),
            ("optional", {"required": False, "kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data"}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.COMPLETE

    def test_optional_only_incomplete_when_any_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("a", {"required": False, "kind": CriterionKind.IDENTITY}),
            ("b", {"required": False, "kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data", "metadata": {"disambiguated": True}}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.INCOMPLETE


class TestBlockingCriteria:
    def test_blocking_insufficient_prevents_complete(self):
        intent = _intent()
        target = _target(intent, [
            ("regular", {}),
            ("must not be blocked", {"blocking": True}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data"}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.INCOMPLETE
        ev_blocking = next(
            ev for ev in report.criterion_evaluations
            if ev.criterion_id == target.criteria[1].criterion_id
        )
        assert ev_blocking.state == SufficiencyState.INSUFFICIENT


class TestAlternativeGroups:
    def test_one_sufficient_another_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("a", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
            ("b", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev_a = next(ev for ev in report.criterion_evaluations if ev.criterion_id == target.criteria[0].criterion_id)
        ev_b = next(ev for ev in report.criterion_evaluations if ev.criterion_id == target.criteria[1].criterion_id)
        assert ev_a.state == SufficiencyState.SUFFICIENT
        assert ev_b.state == SufficiencyState.INSUFFICIENT
        # One satisfied alternative satisfies the group.
        assert report.overall_state == SufficiencyOverallState.COMPLETE

    def test_satisfied_alternative_group_ignores_contradictory_sibling(self):
        intent = _intent()
        target = _target(intent, [
            ("a", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
            ("b", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [
                {
                    "source": "db",
                    "content": "Alice",
                    "metadata": {"disambiguated": True},
                }
            ]),
            (1, [
                {
                    "source": "doc",
                    "content": "contradiction",
                    "metadata": {"contradicts": True},
                }
            ]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev_a = next(ev for ev in report.criterion_evaluations if ev.criterion_id == target.criteria[0].criterion_id)
        ev_b = next(ev for ev in report.criterion_evaluations if ev.criterion_id == target.criteria[1].criterion_id)
        assert ev_a.state == SufficiencyState.SUFFICIENT
        assert ev_b.state == SufficiencyState.CONTRADICTORY
        assert report.overall_state == SufficiencyOverallState.COMPLETE

    def test_no_alternative_sufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("a", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
            ("b", {"kind": CriterionKind.IDENTITY, "alternative_group": "g"}),
        ])
        plan = plan_retrieval(target)
        run, bindings = _run(target, plan, _Adapter({}))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.INCOMPLETE


class TestFailedSteps:
    def test_failed_step_does_not_erase_successful_evaluation(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "data"},
        ]))
        run = execute_retrieval_plan(plan, _Adapter(table, fail_on={plan.steps[1].step_id}))
        bindings = bind_evidence_to_criteria(plan, run)
        report = _suffice(target, plan, run, bindings)
        ev_a = next(ev for ev in report.criterion_evaluations
                    if ev.criterion_id == plan.coverage[0].criterion_id)
        assert ev_a.state == SufficiencyState.SUFFICIENT
        ev_b = next(ev for ev in report.criterion_evaluations
                    if ev.criterion_id == plan.coverage[1].criterion_id)
        assert ev_b.state == SufficiencyState.INSUFFICIENT


class TestDeterminism:
    def test_sufficiency_ids_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        for ev in report.criterion_evaluations:
            assert ev.sufficiency_id.startswith(SUFFICIENCY_PREFIX)
            expected = canonical_sufficiency_id(
                ev.criterion_id, ev.state, ev.candidate_ids,
            )
            assert ev.sufficiency_id == expected

    def test_report_id_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.report_id.startswith(REPORT_PREFIX)
        assert report.report_id == canonical_report_id(plan.plan_id, run.run_id)

    def test_run_id_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        run_a = execute_retrieval_plan(plan, _Adapter({}))
        run_b = execute_retrieval_plan(plan, _Adapter({}))
        assert run_a.run_id == run_b.run_id


class TestNoMutation:
    def test_no_target_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        original_state = target.state
        original_evals = target.evaluations
        _suffice(target, plan, run, bindings)
        assert target.state == original_state
        assert target.evaluations == original_evals

    def test_no_plan_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        original_steps = plan.steps
        original_state = plan.state
        _suffice(target, plan, run, bindings)
        assert plan.steps == original_steps
        assert plan.state == original_state

    def test_no_run_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        original_results = run.step_results
        _suffice(target, plan, run, bindings)
        assert run.step_results == original_results


class TestBindingTrace:
    def test_binding_links_candidate_to_criterion(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice", "metadata": {"disambiguated": True}},
        ]))
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        ev = report.criterion_evaluations[0]
        assert ev.criterion_id == target.criteria[0].criterion_id
        assert ev.target_id == target.target_id
        assert ev.plan_id == plan.plan_id
        assert ev.run_id == run.run_id
        assert len(ev.binding_ids) > 0
        assert len(ev.candidate_ids) > 0

    def test_unbound_candidate_does_not_satisfy(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "data"},
        ]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        # Only bind step 0's candidates — step 1's criterion gets no bindings
        bindings = tuple(
            b for b in bind_evidence_to_criteria(plan, run)
            if b.step_id == plan.steps[0].step_id
        )
        report = _suffice(target, plan, run, bindings)
        ev_b = next(
            ev for ev in report.criterion_evaluations
            if ev.criterion_id == plan.coverage[1].criterion_id
        )
        assert ev_b.state == SufficiencyState.INSUFFICIENT
        assert ev_b.candidate_ids == ()

    def test_one_candidate_binds_to_multiple_criteria(self):
        intent = _intent()
        target = _target(intent, [
            ("a", {"kind": CriterionKind.IDENTITY}),
            ("b", {"kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        multi_step = RetrievalStep(
            step_id="step-multi",
            target_id=plan.target_id,
            plan_id=plan.plan_id,
            need_id="need-multi",
            criterion_ids=(target.criteria[0].criterion_id, target.criteria[1].criterion_id),
            mode=RetrievalMode.ENTITY,
            query_terms=("a",),
            expected_evidence_kind="entity",
            priority=1,
            reason="multi",
            evidence_description="multi-candidate step",
        )
        multi_plan = RetrievalPlan(
            plan_id=plan.plan_id,
            target_id=plan.target_id,
            state=plan.state,
            steps=(multi_step,),
        )
        table = {multi_step.step_id: [
            {"source": "db", "content": "Alice"},
        ]}
        run = execute_retrieval_plan(multi_plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(multi_plan, run)
        assert len(bindings) == 2
        assert all(b.step_id == "step-multi" for b in bindings)


class TestOverallStatePriority:
    def test_contradiction_beats_stale(self):
        intent = _intent()
        target = _target(intent, [
            ("required", {}),
            ("blocking", {"blocking": True, "kind": CriterionKind.TEMPORAL}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (1, [
            {"source": "doc", "content": "contradiction",
             "metadata": {"contradicts": True}},
            {"source": "old", "content": "stale",
             "metadata": {"stale": True}},
        ]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        report = _suffice(target, plan, run, bindings)
        # Blocking criterion has both contradicting and stale → contradictory dominates
        assert report.overall_state == SufficiencyOverallState.CONTRADICTORY

    def test_stale_beats_incomplete(self):
        intent = _intent()
        target = _target(intent, [
            ("required", {"kind": CriterionKind.IDENTITY}),
            ("temporal", {"kind": CriterionKind.TEMPORAL}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (1, [{"source": "old", "content": "stale data",
                  "metadata": {"stale": True}}]),
        )
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.STALE

    def test_complete_when_all_required_sufficient(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data a"}]),
            (1, [{"source": "db", "content": "data b"}]),
        )
        run, bindings = _run(target, plan, _Adapter(table))
        report = _suffice(target, plan, run, bindings)
        assert report.overall_state == SufficiencyOverallState.COMPLETE
