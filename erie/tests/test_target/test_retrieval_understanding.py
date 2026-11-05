"""Tests for ERIE-008 — retrieval understanding reports."""

from __future__ import annotations

import pytest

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
    StepResultState,
    SufficiencyState,
    bind_evidence_to_criteria,
    build_retrieval_understanding_report,
    execute_retrieval_plan,
    plan_retrieval,
)
from erie.target.retrieval.adapter import RetrievalError
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.identity import UNDERSTANDING_PREFIX
from erie.target.retrieval.models import RetrievalStep
from erie.target.retrieval.understanding import (
    UnderstandingNextAction,
)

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
                candidate_id=_cand_id(step, item),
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


def _cand_id(step: RetrievalStep, item: dict) -> str:
    from erie.target.retrieval.identity import canonical_candidate_id
    return canonical_candidate_id(
        step.step_id, item["source"], item["content"]
    )


def _table(plan, *specs):
    """Build a {step_id: [items]} dict from (criterion_index, items) pairs."""
    table = {}
    for idx, items in specs:
        table[plan.steps[idx].step_id] = items
    return table


def _pipeline(target, plan, adapter):
    """Run plan → execute → bind → suffice → understand."""
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    from erie.target.retrieval import evaluate_evidence_sufficiency
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    report = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    return run, bindings, sufficiency, report


# ─── tests ──────────────────────────────────────────────────────────────


class TestCompleteReport:
    def test_answer_ready_when_all_required_sufficient(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "doc", "content": "employee record"}]),
        )
        _, _, _, report = _pipeline(target, plan, _Adapter(table))
        assert report.next_action == UnderstandingNextAction.ANSWER_READY
        assert report.criterion_summaries[0].sufficiency_state == SufficiencyState.SUFFICIENT
        assert report.criterion_summaries[1].sufficiency_state == SufficiencyState.SUFFICIENT

    def test_required_insufficient_produces_unresolved_gap(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        # Only step 0 gets candidates — step 1 (criterion 1) gets nothing
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, report = _pipeline(target, plan, _Adapter(table))
        assert report.criterion_summaries[1].sufficiency_state == SufficiencyState.INSUFFICIENT
        assert report.criterion_summaries[1].criterion_id in report.unresolved_gaps

    def test_required_insufficient_prevents_answer_readiness(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, report = _pipeline(target, plan, _Adapter(table))
        assert report.next_action != UnderstandingNextAction.ANSWER_READY


class TestContradiction:
    def test_contradiction_produces_contradiction_summary(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradicts claim",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.CONTRADICTORY
        assert understanding.criterion_summaries[0].criterion_id in understanding.contradictions

    def test_contradiction_dominates_answer_readiness(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "verify ownership"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "doc", "content": "contradiction",
                  "metadata": {"contradicts": True}}]),
        )
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.RESOLVE_CONTRADICTION

    def test_blocking_contradiction_produces_resolve_contradiction(self):
        intent = _intent()
        target = _target(intent, [(
            "must be true",
            {"blocking": True},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradicts",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.RESOLVE_CONTRADICTION


class TestStaleEvidence:
    def test_stale_temporal_produces_stale_summary(self):
        intent = _intent()
        target = _target(intent, [(
            "when did this happen",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"content": "old data", "source": "archive",
             "metadata": {"stale": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.STALE
        assert understanding.criterion_summaries[0].criterion_id in understanding.stale_evidence

    def test_stale_required_produces_refresh_stale(self):
        intent = _intent()
        target = _target(intent, [(
            "when did this happen",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"content": "old data", "source": "archive",
             "metadata": {"stale": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.REFRESH_STALE_EVIDENCE

    def test_stale_does_not_affect_non_temporal(self):
        intent = _intent()
        target = _target(intent, [(
            "what happened",
            {"kind": CriterionKind.EVIDENCE},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"content": "evidence", "source": "doc",
             "metadata": {"stale": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        # Non-temporal stale candidate: still sufficient (stale only checked for TEMPORAL)
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.SUFFICIENT


class TestAmbiguity:
    def test_ambiguous_criterion_produces_summary(self):
        intent = _intent()
        target = create_target(intent, ("what is true",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"content": "unclear", "source": "doc",
             "metadata": {"ambiguous": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.AMBIGUOUS
        assert understanding.criterion_summaries[0].criterion_id in understanding.ambiguities

    def test_missing_discriminator_produces_summary(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"content": "Alice", "source": "db"},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.MISSING_DISCRIMINATOR
        assert understanding.criterion_summaries[0].criterion_id in understanding.missing_discriminators


class TestEmptyRetrieval:
    def test_empty_run_no_candidates_no_bindings(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        _, bindings, sufficiency, understanding = _pipeline(
            target, plan, _Adapter({})
        )
        assert understanding.retrieval_summary.candidate_count == 0
        assert understanding.retrieval_summary.binding_count == 0
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.INSUFFICIENT
        assert understanding.criterion_summaries[0].candidate_ids == ()
        assert understanding.criterion_summaries[0].binding_ids == ()


class TestFailedSteps:
    def test_failed_step_reflected_in_retrieval_summary(self):
        from erie.target.retrieval import evaluate_evidence_sufficiency
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(
            plan, _Adapter(_table(plan, (0, [{"source": "db", "content": "Alice"}])),
                           fail_on={plan.steps[1].step_id}),
        )
        bindings = bind_evidence_to_criteria(plan, run)
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        report = build_retrieval_understanding_report(
            target, plan, run, bindings, suff
        )
        assert report.retrieval_summary.failed_step_count == 1
        assert plan.steps[1].step_id in report.retrieval_summary.failed_step_ids

    def test_successful_steps_visible_when_another_failed(self):
        from erie.target.retrieval import evaluate_evidence_sufficiency
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(
            plan, _Adapter(_table(plan, (0, [{"source": "db", "content": "Alice"}])),
                           fail_on={plan.steps[1].step_id}),
        )
        bindings = bind_evidence_to_criteria(plan, run)
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        report = build_retrieval_understanding_report(
            target, plan, run, bindings, suff
        )
        step0 = plan.steps[0]
        result0 = next(sr for sr in run.step_results if sr.step_id == step0.step_id)
        assert result0.state == StepResultState.COMPLETE
        assert len(result0.candidates) == 1
        assert len(report.evidence_summaries) == 1


class TestOptionalCriteria:
    def test_required_complete_optional_unresolved_state_contract(self):
        """Required-complete means ANSWER_READY; optional gaps are refinements.

        Sufficiency COMPLETE and understanding ANSWER_READY agree: optional
        unresolved criteria are reported as gaps, never answer-blocking.
        """
        from erie.target.retrieval import SufficiencyOverallState

        intent = _intent()
        target = _target(intent, [
            ("required fact", {}),
            ("optional refinement", {"required": False, "kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "required evidence"}]),
        )

        run, bindings, sufficiency, understanding = _pipeline(
            target,
            plan,
            _Adapter(table),
        )

        assert sufficiency.overall_state == SufficiencyOverallState.COMPLETE
        assert understanding.next_action == UnderstandingNextAction.ANSWER_READY
        # The optional gap remains visible as a reported refinement.
        assert target.criteria[1].criterion_id in understanding.unresolved_gaps

    def test_optional_insufficient_does_not_block_answer_readiness(self):
        intent = _intent()
        target = _target(intent, [
            ("required fact", {}),
            ("nice to know", {"required": False}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (1, [{"source": "db", "content": "data"}]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        # Step 0 (required) has no candidates; step 1 (optional) has one
        # Required is insufficient → not answer-ready
        assert understanding.next_action != UnderstandingNextAction.ANSWER_READY

    def test_optional_only_answer_ready_when_all_sufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("nice to know a", {"required": False}),
            ("nice to know b", {"required": False}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data a"}]),
            (1, [{"source": "doc", "content": "data b"}]),
        )
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.ANSWER_READY

    def test_optional_only_not_answer_ready_when_some_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("nice to know a", {"required": False}),
            ("nice to know b", {"required": False}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "data a"}]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        # crit_a has candidates, crit_b doesn't
        assert understanding.next_action != UnderstandingNextAction.ANSWER_READY


class TestAlternativeGroups:
    def test_group_satisfied_when_one_alternative_sufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("alice identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
            ("bob identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
        ])
        plan = plan_retrieval(target)
        # Only step 0 (crit_a) gets a disambiguated candidate
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice",
             "metadata": {"disambiguated": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.ANSWER_READY
        assert understanding.criterion_summaries[0].sufficiency_state == SufficiencyState.SUFFICIENT

    def test_group_unresolved_when_no_alternative_sufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("alice identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
            ("bob identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
        ])
        plan = plan_retrieval(target)
        # Neither gets disambiguated candidates
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "db", "content": "Bob"}]),
        )
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action != UnderstandingNextAction.ANSWER_READY
        assert target.criteria[0].criterion_id in understanding.missing_discriminators
        assert target.criteria[1].criterion_id in understanding.missing_discriminators


class TestBlockingCriteria:
    def test_blocking_prevents_answer_readiness_when_not_sufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("required fact", {}),
            ("must not be false", {"blocking": True, "kind": CriterionKind.CONSISTENCY}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "data"}]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        # crit_b (blocking) has no candidates → INSUFFICIENT
        assert understanding.next_action != UnderstandingNextAction.ANSWER_READY

    def test_blocking_contradiction_dominates(self):
        intent = _intent()
        target = _target(intent, [("must be true", {"blocking": True, "kind": CriterionKind.CONSISTENCY})])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradiction",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.next_action == UnderstandingNextAction.RESOLVE_CONTRADICTION


class TestTrace:
    def test_candidate_traces_to_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _pipeline(target, plan, _Adapter(table))
        ev = understanding.evidence_summaries[0]
        assert ev.candidate_id
        assert len(ev.criterion_ids) >= 1
        assert plan.steps[0].criterion_ids[0] in ev.criterion_ids

    def test_criterion_summary_includes_binding_and_candidate_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, bindings, _, understanding = _pipeline(target, plan, _Adapter(table))
        cs = understanding.criterion_summaries[0]
        assert len(cs.binding_ids) == len(bindings)
        assert cs.candidate_ids
        assert cs.binding_ids

    def test_report_links_to_all_trace_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, suff, understanding = _pipeline(target, plan, _Adapter(table))
        assert understanding.report_id.startswith(UNDERSTANDING_PREFIX)
        assert understanding.target_id == target.target_id
        assert understanding.plan_id == plan.plan_id
        assert understanding.run_id == suff.run_id
        assert understanding.sufficiency_report_id == suff.report_id


class TestRetrievalSummary:
    def test_includes_planned_executed_empty_failed_counts(self):
        from erie.target.retrieval import evaluate_evidence_sufficiency
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b", "criterion c"))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(
            plan,
            _Adapter(
                _table(plan, (0, [{"source": "db", "content": "data"}])),
                fail_on={plan.steps[1].step_id},
            ),
        )
        bindings = bind_evidence_to_criteria(plan, run)
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        report = build_retrieval_understanding_report(
            target, plan, run, bindings, suff
        )
        rs = report.retrieval_summary
        assert rs.planned_step_count == len(plan.steps)
        assert rs.executed_step_count == len(run.step_results)
        assert rs.failed_step_count == 1
        assert rs.empty_step_count == 1

    def test_modes_used_is_sorted(self):
        intent = _intent()
        target = create_target(intent, ("criterion a",))
        plan = plan_retrieval(target)
        _, _, _, understanding = _pipeline(
            target, plan, _Adapter(_table(plan, (0, [{"source": "db", "content": "data"}])))
        )
        assert understanding.retrieval_summary.modes_used == tuple(
            sorted(understanding.retrieval_summary.modes_used)
        )

    def test_failed_and_empty_step_ids_collected(self):
        from erie.target.retrieval import evaluate_evidence_sufficiency
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b", "criterion c"))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(
            plan,
            _Adapter(
                _table(plan, (0, [{"source": "db", "content": "data"}])),
                fail_on={plan.steps[1].step_id},
            ),
        )
        # step 2 gets no candidates → EMPTY
        bindings = bind_evidence_to_criteria(plan, run)
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        report = build_retrieval_understanding_report(
            target, plan, run, bindings, suff
        )
        rs = report.retrieval_summary
        assert plan.steps[1].step_id in rs.failed_step_ids
        assert plan.steps[2].step_id in rs.empty_step_ids

    def test_empty_step_ids_populated_when_no_candidates(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        run = execute_retrieval_plan(plan, _Adapter({}))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import (
            build_retrieval_understanding_report,
            evaluate_evidence_sufficiency,
        )
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        report = build_retrieval_understanding_report(target, plan, run, bindings, suff)
        empty_count = report.retrieval_summary.empty_step_count
        assert empty_count == len(report.retrieval_summary.empty_step_ids)


class TestDeterminism:
    def test_report_id_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, suff, report1 = _pipeline(target, plan, _Adapter(table))
        _, _, _, report2 = _pipeline(target, plan, _Adapter(table))
        assert report1.report_id == report2.report_id

    def test_criterion_summary_ordering_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("criterion b", "criterion a"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "B"}]),
            (1, [{"source": "doc", "content": "A"}]),
        )
        _, _, _, report1 = _pipeline(target, plan, _Adapter(table))
        _, _, _, report2 = _pipeline(target, plan, _Adapter(table))
        ids1 = tuple(cs.criterion_id for cs in report1.criterion_summaries)
        ids2 = tuple(cs.criterion_id for cs in report2.criterion_summaries)
        assert ids1 == ids2

    def test_evidence_summary_ordering_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("criterion a",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db2", "content": "z"},
            {"source": "db1", "content": "a"},
        ]))
        _, _, _, report1 = _pipeline(target, plan, _Adapter(table))
        _, _, _, report2 = _pipeline(target, plan, _Adapter(table))
        ids1 = tuple(es.candidate_id for es in report1.evidence_summaries)
        ids2 = tuple(es.candidate_id for es in report2.evidence_summaries)
        assert ids1 == ids2

    def test_next_action_priority_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [
                {"source": "doc", "content": "contradiction",
                 "metadata": {"contradicts": True}},
                {"source": "old", "content": "stale",
                 "metadata": {"stale": True}},
            ]),
            (1, [{"source": "doc2", "content": "ambiguous",
                  "metadata": {"ambiguous": True}}]),
        )
        _, _, _, report1 = _pipeline(target, plan, _Adapter(table))
        _, _, _, report2 = _pipeline(target, plan, _Adapter(table))
        assert report1.next_action == report2.next_action


class TestNoMutation:
    def test_no_target_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice",
                                   "metadata": {"disambiguated": True}}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        original_evaluations = target.evaluations
        original_criteria = target.criteria
        original_state = target.state
        build_retrieval_understanding_report(target, plan, run, bindings, suff)
        assert target.evaluations == original_evaluations
        assert target.criteria == original_criteria
        assert target.state == original_state

    def test_no_plan_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        original_steps = plan.steps
        original_state = plan.state
        original_coverage = plan.coverage
        build_retrieval_understanding_report(target, plan, run, bindings, suff)
        assert plan.steps == original_steps
        assert plan.state == original_state
        assert plan.coverage == original_coverage

    def test_no_run_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        original_results = run.step_results
        original_candidates = run.total_candidates
        build_retrieval_understanding_report(target, plan, run, bindings, suff)
        assert run.step_results == original_results
        assert run.total_candidates == original_candidates

    def test_no_bindings_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        original_bindings = tuple(bindings)
        build_retrieval_understanding_report(target, plan, run, bindings, suff)
        assert tuple(bindings) == original_bindings

    def test_no_sufficiency_report_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        bindings = bind_evidence_to_criteria(plan, run)
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, bindings)
        original_criterion_evals = tuple(suff.criterion_evaluations)
        original_satisfied = suff.satisfied_criterion_ids
        build_retrieval_understanding_report(target, plan, run, bindings, suff)
        assert tuple(suff.criterion_evaluations) == original_criterion_evals
        assert suff.satisfied_criterion_ids == original_satisfied


class TestEvidenceTrace:
    def test_unbound_candidate_not_in_criterion_summary(self):
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "data"}]))
        run = execute_retrieval_plan(plan, _Adapter(table))
        # Manually bind only step 0's candidates — step 1's candidates are "unbound"
        # But with this table, step 1 has no candidates, so no unbound candidates exist.
        # Use a table where step 0 and 1 both have candidates, but we only bind step 0.
        table2 = _table(
            plan,
            (0, [{"source": "db", "content": "data a"}]),
            (1, [{"source": "doc", "content": "data b"}]),
        )
        run = execute_retrieval_plan(plan, _Adapter(table2))
        # Only bind criterion 0's step
        full_bindings = bind_evidence_to_criteria(plan, run)
        criterion_0_id = plan.steps[0].criterion_ids[0]
        partial_bindings = tuple(
            b for b in full_bindings if b.criterion_id == criterion_0_id
        )
        from erie.target.retrieval import evaluate_evidence_sufficiency
        suff = evaluate_evidence_sufficiency(target, plan, run, partial_bindings)
        report = build_retrieval_understanding_report(
            target, plan, run, partial_bindings, suff
        )
        # The unbound candidate (from step 1) should appear in evidence_summaries
        assert len(report.evidence_summaries) == 2
        # But criterion 1's summary should have no candidates (unbound)
        crit_1_summary = next(
            cs for cs in report.criterion_summaries
            if cs.criterion_id == plan.steps[1].criterion_ids[0]
        )
        assert crit_1_summary.candidate_ids == ()

    def test_report_uses_sufficiency_report_not_recompute(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, suff, understanding = _pipeline(target, plan, _Adapter(table))
        # The report's criterion states must match the sufficiency report's states
        for cs, sev in zip(understanding.criterion_summaries, suff.criterion_evaluations):
            assert cs.sufficiency_state == sev.state
            assert cs.criterion_id == sev.criterion_id

    def test_rejects_sufficiency_report_from_different_target(self):
        target_a = create_target(_intent("resolve alice's employer"), ("identify alice",))
        plan_a = plan_retrieval(target_a)
        run_a, bindings_a, _, _ = _pipeline(target_a, plan_a, _Adapter({}))

        target_b = create_target(_intent("resolve bob's employer"), ("identify bob",))
        plan_b = plan_retrieval(target_b)
        _, _, sufficiency_b, _ = _pipeline(target_b, plan_b, _Adapter({}))

        with pytest.raises(ValueError, match="mismatched sufficiency report"):
            build_retrieval_understanding_report(
                target_a, plan_a, run_a, bindings_a, sufficiency_b
            )
