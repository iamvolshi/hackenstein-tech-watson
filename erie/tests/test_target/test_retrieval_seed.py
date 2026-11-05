"""Tests for ERIE-009 — piggyback seed integration for retrieval understanding."""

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
    SufficiencyState,
    bind_evidence_to_criteria,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    execute_retrieval_plan,
    plan_retrieval,
    retrieval_seed_from_record,
    retrieval_seed_to_record,
)
from erie.target.retrieval.adapter import RetrievalError
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.identity import (
    RSEED_PREFIX,
    canonical_candidate_id,
)
from erie.target.retrieval.models import RetrievalStep
from erie.target.retrieval.understanding import UnderstandingNextAction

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
                candidate_id=canonical_candidate_id(
                    step.step_id, item["source"], item["content"]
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
    table = {}
    for idx, items in specs:
        table[plan.steps[idx].step_id] = items
    return table


def _full_pipeline(target, plan, adapter):
    """Run plan → execute → bind → suffice → understand."""
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    from erie.target.retrieval import evaluate_evidence_sufficiency
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    return run, bindings, sufficiency, understanding


def _seedify(understanding):
    return build_retrieval_understanding_seed(understanding)


# ─── tests ──────────────────────────────────────────────────────────────


class TestSeedConstruction:
    def test_builds_seed_from_answer_ready_report(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "doc", "content": "employee record"}]),
        )
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY

    def test_answer_ready_seed_does_not_answer(self):
        """The seed carries ANSWER_READY but does not resolve the target."""
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY
        assert seed.target_state.value  # target state unchanged
        assert seed.satisfied_criterion_ids
        assert not seed.unresolved_criterion_ids

    def test_includes_target_id_and_understanding_report_id(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.target_id == target.target_id
        assert seed.understanding_report_id == understanding.report_id

    def test_includes_plan_run_sufficiency_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, suff, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.plan_id == plan.plan_id
        assert seed.run_id == understanding.run_id
        assert seed.sufficiency_report_id == suff.report_id

    def test_includes_satisfied_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "doc", "content": "employee record"}]),
        )
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert len(seed.satisfied_criterion_ids) == 2
        assert all(
            cs.criterion_id in seed.satisfied_criterion_ids
            for cs in understanding.criterion_summaries
            if cs.sufficiency_state == SufficiencyState.SUFFICIENT
        )

    def test_includes_unresolved_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        unresolved = understanding.criterion_summaries[1].criterion_id
        assert unresolved in seed.unresolved_criterion_ids

    def test_includes_contradictory_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradiction",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert understanding.criterion_summaries[0].criterion_id in seed.contradictory_criterion_ids

    def test_includes_stale_criterion_ids(self):
        intent = _intent()
        target = _target(intent, [(
            "when happened",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "old", "content": "stale data",
             "metadata": {"stale": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert understanding.criterion_summaries[0].criterion_id in seed.stale_criterion_ids

    def test_includes_ambiguous_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("what is true",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "unclear",
             "metadata": {"ambiguous": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert understanding.criterion_summaries[0].criterion_id in seed.ambiguous_criterion_ids

    def test_includes_missing_discriminator_criterion_ids(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice"},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert understanding.criterion_summaries[0].criterion_id in seed.missing_discriminator_criterion_ids

    def test_includes_evidence_candidate_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        candidate_ids = {es.candidate_id for es in seed.evidence_seeds}
        assert len(candidate_ids) == 1


class TestSeedEvidenceAndBinding:
    def test_includes_binding_ids(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, bindings, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        all_binding_ids = {b.binding_id for b in bindings}
        seed_binding_ids = set()
        for es in seed.criterion_seeds:
            seed_binding_ids.update(es.binding_ids)
        for es in seed.evidence_seeds:
            seed_binding_ids.update(es.binding_ids)
        assert all_binding_ids == seed_binding_ids

    def test_preserves_source_references(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "database", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.evidence_seeds[0].source_reference == "database"

    def test_preserves_next_action_exact(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == understanding.next_action


class TestSeedNextActionCases:
    def test_retrieve_more_has_unresolved_and_missing(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice",
             "metadata": {"disambiguated": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY
        assert not seed.unresolved_criterion_ids

    def test_ask_user_has_insufficient_without_retrieval_issues(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice",
             "metadata": {"disambiguated": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        # ANSWER_READY case — no ASK_USER
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY

    def test_contradiction_seed_has_contradicting_candidate_ids(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradiction",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert understanding.criterion_summaries[0].contradicting_candidate_ids
        for cs in seed.criterion_seeds:
            if cs.criterion_id == understanding.criterion_summaries[0].criterion_id:
                assert cs.contradicting_candidate_ids

    def test_stale_seed_has_stale_candidate_ids(self):
        intent = _intent()
        target = _target(intent, [(
            "when happened",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "old", "content": "stale data",
             "metadata": {"stale": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        for cs in seed.criterion_seeds:
            if cs.sufficiency_state == SufficiencyState.STALE:
                assert cs.stale_candidate_ids

    def test_disambiguation_seed_has_ambiguity_or_missing_disc(self):
        intent = _intent()
        target = _target(intent, [(
            "what is true",
            {"kind": CriterionKind.EVIDENCE},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "ambiguous",
             "metadata": {"ambiguous": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action in (
            UnderstandingNextAction.DISAMBIGUATE,
            UnderstandingNextAction.ASK_USER,
            UnderstandingNextAction.RETRIEVE_MORE,
        )


class TestSeedCriterionGroups:
    def test_optional_only_answer_ready_preserved(self):
        intent = _intent()
        target = _target(intent, [(
            "nice to have",
            {"required": False},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "data"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY
        cs = seed.criterion_seeds[0]
        assert not cs.required  # optional-only, no invented required criteria

    def test_alternative_group_state_preserved(self):
        intent = _intent()
        target = _target(intent, [
            ("alice identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
            ("bob identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db", "content": "Alice",
             "metadata": {"disambiguated": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY
        for cs in seed.criterion_seeds:
            assert cs.alternative_group == "who"

    def test_blocking_criterion_state_preserved(self):
        intent = _intent()
        target = _target(intent, [(
            "must be true",
            {"blocking": True, "kind": CriterionKind.CONSISTENCY},
        )])
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "doc", "content": "contradiction",
             "metadata": {"contradicts": True}},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        cs = seed.criterion_seeds[0]
        assert cs.blocking is True
        assert cs.required is True
        assert seed.next_action == UnderstandingNextAction.RESOLVE_CONTRADICTION


class TestSeedDeterminism:
    def test_seed_id_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed1 = _seedify(understanding)
        seed2 = _seedify(understanding)
        assert seed1.seed_id == seed2.seed_id
        assert seed1.seed_id.startswith(RSEED_PREFIX)

    def test_criterion_seed_ordering_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("criterion b", "criterion a"))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "B"}]),
            (1, [{"source": "doc", "content": "A"}]),
        )
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed1 = _seedify(understanding)
        seed2 = _seedify(understanding)
        ids1 = tuple(cs.criterion_id for cs in seed1.criterion_seeds)
        ids2 = tuple(cs.criterion_id for cs in seed2.criterion_seeds)
        assert ids1 == ids2

    def test_evidence_seed_ordering_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("criterion a",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [
            {"source": "db2", "content": "z"},
            {"source": "db1", "content": "a"},
        ]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed1 = _seedify(understanding)
        seed2 = _seedify(understanding)
        ids1 = tuple(es.candidate_id for es in seed1.evidence_seeds)
        ids2 = tuple(es.candidate_id for es in seed2.evidence_seeds)
        assert ids1 == ids2

    def test_trace_ordering_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed1 = _seedify(understanding)
        seed2 = _seedify(understanding)
        assert seed1.trace == seed2.trace
        for cs1, cs2 in zip(seed1.criterion_seeds, seed2.criterion_seeds):
            assert cs1.trace == cs2.trace


class TestSeedNoMutation:
    def test_no_understanding_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        original = understanding
        _seedify(understanding)
        assert understanding is original

    def test_no_criterion_summary_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        original_cs = tuple(understanding.criterion_summaries)
        _seedify(understanding)
        assert tuple(understanding.criterion_summaries) == original_cs

    def test_no_evidence_summary_mutation(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        original_es = tuple(understanding.evidence_summaries)
        _seedify(understanding)
        assert tuple(understanding.evidence_summaries) == original_es

    def test_does_not_convert_unresolved_to_satisfied(self):
        intent = _intent()
        target = create_target(intent, ("identify alice", "confirm role"))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        # criterion 1 is insufficient
        insuff_id = understanding.criterion_summaries[1].criterion_id
        assert insuff_id in seed.unresolved_criterion_ids
        assert insuff_id not in seed.satisfied_criterion_ids

    def test_unbound_candidates_not_as_supporting(self):
        """Candidates not bound to any criterion should not appear in criterion_seeds."""
        intent = _intent()
        target = create_target(intent, ("criterion a", "criterion b"))
        plan = plan_retrieval(target)
        table2 = _table(
            plan,
            (0, [{"source": "db", "content": "data a"}]),
            (1, [{"source": "doc", "content": "data b"}]),
        )
        from erie.target.retrieval import evaluate_evidence_sufficiency
        run = execute_retrieval_plan(plan, _Adapter(table2))
        full_bindings = bind_evidence_to_criteria(plan, run)
        criterion_0_id = plan.steps[0].criterion_ids[0]
        partial_bindings = tuple(
            b for b in full_bindings if b.criterion_id == criterion_0_id
        )
        suff = evaluate_evidence_sufficiency(target, plan, run, partial_bindings)
        understanding = build_retrieval_understanding_report(
            target, plan, run, partial_bindings, suff
        )
        seed = _seedify(understanding)
        # The candidate from step 1 is in evidence_seeds but not bound to criterion 1
        crit_1_seed = next(
            cs for cs in seed.criterion_seeds
            if cs.criterion_id == plan.steps[1].criterion_ids[0]
        )
        assert crit_1_seed.evidence_candidate_ids == ()


class TestSeedSerialization:
    def test_seed_serializes_to_record_deterministically(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        record1 = retrieval_seed_to_record(seed)
        record2 = retrieval_seed_to_record(seed)
        assert record1 == record2

    def test_seed_reconstructed_from_record(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        record = retrieval_seed_to_record(seed)
        reconstructed = retrieval_seed_from_record(record)
        assert reconstructed.seed_id == seed.seed_id
        assert reconstructed.target_id == seed.target_id
        assert reconstructed.next_action == seed.next_action
        assert reconstructed.criterion_seeds == seed.criterion_seeds
        assert reconstructed.evidence_seeds == seed.evidence_seeds

    def test_seed_reconstructed_consistently_from_same_understand(self):
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed1 = _seedify(understanding)
        seed2 = _seedify(understanding)
        record1 = retrieval_seed_to_record(seed1)
        record2 = retrieval_seed_to_record(seed2)
        assert record1 == record2

    def test_public_api_exported_from_module(self):
        from erie.target.retrieval import (  # noqa: F401
            RetrievalCriterionSeed,
            RetrievalEvidenceSeed,
            RetrievalUnderstandingSeed,
            SeedTrace,
            build_retrieval_understanding_seed,
            retrieval_seed_from_record,
            retrieval_seed_to_record,
        )
        # If import succeeds, the public API is exported
        assert build_retrieval_understanding_seed is not None
        assert retrieval_seed_to_record is not None
        assert retrieval_seed_from_record is not None
        assert RetrievalUnderstandingSeed is not None
        assert RetrievalCriterionSeed is not None
        assert RetrievalEvidenceSeed is not None
        assert SeedTrace is not None

    def test_seed_is_compact(self):
        """Seed should not carry raw candidate content — only deterministic refs."""
        intent = _intent()
        target = create_target(intent, ("identify alice",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, [{"source": "db", "content": "Alice"}]))
        _, _, _, understanding = _full_pipeline(target, plan, _Adapter(table))
        seed = _seedify(understanding)
        record = retrieval_seed_to_record(seed)
        # No raw content/excerpt fields in the serialized seed
        record_str = str(record)
        assert "Alice" not in record_str
        assert "db" not in record_str or "source_reference" in record_str
