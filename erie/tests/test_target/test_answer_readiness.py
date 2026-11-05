"""Tests for ERIE-010 — answer readiness packets from retrieval understanding seeds."""

from __future__ import annotations

from erie.target import (
    CriterionKind,
    TargetState,
    create_criterion,
    create_intent,
    create_target,
)
from erie.target.identity import canonical_target_id
from erie.target.retrieval import (
    ARBLK_PREFIX,
    ARING_PREFIX,
    ARPKT_PREFIX,
    AnswerReadinessState,
    RetrievalCriterionSeed,
    RetrievalEvidenceSeed,
    RetrievalUnderstandingSeed,
    SeedTrace,
    SufficiencyState,
    UnderstandingNextAction,
    answer_readiness_packet_from_record,
    answer_readiness_packet_to_record,
    bind_evidence_to_criteria,
    build_answer_readiness_packet,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    plan_retrieval,
)
from erie.target.retrieval.adapter import RetrievalError
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.identity import canonical_candidate_id
from erie.target.retrieval.models import RetrievalStep

# ─── helpers ────────────────────────────────────────────────────────────


def _intent(desc: str = "resolve alice's employer"):
    return create_intent(desc)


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
                evidence_kind=item.get("evidence_kind", step.expected_evidence_kind),
                retrieval_mode=step.mode.value,
                matched_terms=step.query_terms,
                provenance=item.get("provenance", "test"),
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
    """Run plan → execute → bind → suffice → understand → seed."""
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    return run, bindings, sufficiency, understanding, seed


def _packetify(seed):
    return build_answer_readiness_packet(seed)


def _ready_target():
    """A simple two-criterion target that becomes answer-ready with evidence."""
    intent = _intent()
    target = create_target(intent, ("identify alice", "confirm role"))
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "db", "content": "Alice"}]),
        (1, [{"source": "doc", "content": "employee record"}]),
    )
    _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
    return target, plan, seed


def _manual_seed(**overrides):
    """Build a minimal seed for edge-case tests (NO_ACTION, unbound evidence)."""
    from erie.target.retrieval.identity import canonical_retrieval_seed_id

    defaults = dict(
        seed_id=canonical_retrieval_seed_id("rsrpt_manual"),
        target_id="target_manual",
        target_objective="manual test target",
        target_state=TargetState.UNKNOWN,
        understanding_report_id="rsrpt_manual",
        plan_id="rplan_manual",
        run_id="rrun_manual",
        sufficiency_report_id="rsuff_manual",
        next_action=UnderstandingNextAction.NO_ACTION,
        reason="",
        satisfied_criterion_ids=(),
        unresolved_criterion_ids=(),
        contradictory_criterion_ids=(),
        stale_criterion_ids=(),
        ambiguous_criterion_ids=(),
        missing_discriminator_criterion_ids=(),
        criterion_seeds=(),
        evidence_seeds=(),
        failed_step_ids=(),
        empty_step_ids=(),
        modes_attempted=(),
        trace=SeedTrace(
            target_id="target_manual",
            understanding_report_id="rsrpt_manual",
        ),
    )
    defaults.update(overrides)
    return RetrievalUnderstandingSeed(**defaults)


def _make_criterion_seed(
    criterion_id="criterion_test",
    required=True,
    kind="evidence",
    state=SufficiencyState.SUFFICIENT,
    candidate_ids=(),
    **kwargs,
):
    return RetrievalCriterionSeed(
        criterion_id=criterion_id,
        criterion_description="test criterion",
        criterion_kind=kind,
        required=required,
        blocking=kwargs.get("blocking", False),
        alternative_group=kwargs.get("alternative_group", ""),
        sufficiency_state=state,
        evidence_candidate_ids=tuple(sorted(candidate_ids)),
        binding_ids=tuple(sorted(k for k in kwargs.get("binding_ids", ()))),
        contradicting_candidate_ids=tuple(
            sorted(kwargs.get("contradicting_candidate_ids", ()))
        ),
        stale_candidate_ids=tuple(
            sorted(kwargs.get("stale_candidate_ids", ()))
        ),
        missing_evidence=tuple(sorted(kwargs.get("missing_evidence", ()))),
        summary=kwargs.get("summary", "Sufficient"),
        unresolved_reason=kwargs.get("unresolved_reason", ""),
        trace=kwargs.get(
            "trace",
            SeedTrace(
                target_id="target_manual",
                criterion_id=criterion_id,
                understanding_report_id="rsrpt_manual",
            ),
        ),
    )


def _make_evidence_seed(
    candidate_id="rcand_test",
    criterion_ids=(),
    source_reference="src",
    **kwargs,
):
    return RetrievalEvidenceSeed(
        candidate_id=candidate_id,
        criterion_ids=tuple(sorted(criterion_ids)),
        binding_ids=tuple(sorted(kwargs.get("binding_ids", ()))),
        step_id=kwargs.get("step_id", "rstep_test"),
        retrieval_mode=kwargs.get("retrieval_mode", "semantic"),
        evidence_kind=kwargs.get("evidence_kind", "evidence"),
        source_reference=source_reference,
        sufficiency_role=kwargs.get("sufficiency_role", "supporting"),
        summary=kwargs.get("summary", "evidence"),
        trace=kwargs.get(
            "trace",
            SeedTrace(
                target_id="target_manual",
                candidate_id=candidate_id,
                understanding_report_id="rsrpt_manual",
            ),
        ),
    )


# ─── tests: READY ───────────────────────────────────────────────────────


class TestReady:
    def test_ready_produces_ready(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.READY

    def test_ready_packet_no_final_answer_text(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        record = answer_readiness_packet_to_record(packet)
        assert "answer_text" not in record
        assert "response" not in record

    def test_ready_includes_seed_id(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        assert packet.seed_id == seed.seed_id

    def test_ready_includes_target_id(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        assert packet.target_id == seed.target_id

    def test_ready_includes_understanding_report_id(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        assert packet.understanding_report_id == seed.understanding_report_id

    def test_ready_includes_ingredients_for_satisfied_criteria(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        assert len(packet.answer_ingredients) == 2
        assert all(
            i.sufficiency_state == SufficiencyState.SUFFICIENT
            for i in packet.answer_ingredients
        )

    def test_ingredients_include_criterion_ids(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        crit_ids = {
            i.criterion_id for i in packet.answer_ingredients
        }
        assert crit_ids == set(seed.satisfied_criterion_ids)

    def test_ingredients_include_evidence_candidate_ids(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        for ing in packet.answer_ingredients:
            assert ing.evidence_candidate_ids

    def test_ingredients_include_binding_ids(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        for ing in packet.answer_ingredients:
            assert ing.binding_ids

    def test_ingredients_include_source_references(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        for ing in packet.answer_ingredients:
            assert ing.source_references

    def test_ingredients_include_trace_references(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        for ing in packet.answer_ingredients:
            assert ing.trace_references


# ─── tests: contradiction ──────────────────────────────────────────────


class TestContradiction:
    def test_contradiction_produces_blocked_contradiction(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_CONTRADICTION

    def test_contradiction_blocker_includes_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_CONTRADICTION
        ]
        assert len(blks) == 1
        assert seed.contradictory_criterion_ids
        assert blks[0].affected_criterion_ids == seed.contradictory_criterion_ids

    def test_contradiction_blocker_includes_contradicting_candidate_ids(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_CONTRADICTION
        ]
        assert blks
        crit_seed = seed.criterion_seeds[0]
        for cid in crit_seed.contradicting_candidate_ids:
            assert cid in blks[0].evidence_candidate_ids

    def test_contradiction_dominates_all_other_blockers(self):
        intent = _intent()
        target = _target(intent, [
            ("determine ownership", {}),
            ("when did it happen", {"kind": CriterionKind.TEMPORAL}),
            ("what is true", {"kind": CriterionKind.EVIDENCE}),
            ("identify alice", {"kind": CriterionKind.IDENTITY}),
            ("fill gap", {}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
            (1, [{"source": "old", "content": "stale data", "metadata": {"stale": True}}]),
            (2, [{"source": "doc", "content": "ambiguous", "metadata": {"ambiguous": True}}]),
            (3, [{"source": "db", "content": "unverified"}]),
            (4, []),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_CONTRADICTION
        assert len(packet.blockers) == 5


# ─── tests: stale ────────────────────────────────────────────────────────


class TestStale:
    def test_stale_produces_blocked_stale(self):
        intent = _intent()
        target = _target(intent, [(
            "when did it happen",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "old", "content": "stale data", "metadata": {"stale": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_STALE

    def test_stale_blocker_includes_criterion_and_candidate_ids(self):
        intent = _intent()
        target = _target(intent, [(
            "when did it happen",
            {"kind": CriterionKind.TEMPORAL},
        )])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "old", "content": "stale data", "metadata": {"stale": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_STALE
        ]
        assert len(blks) == 1
        assert blks[0].affected_criterion_ids
        assert blks[0].evidence_candidate_ids

    def test_stale_dominates_ambiguity_missing_disc_and_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("when did it happen", {"kind": CriterionKind.TEMPORAL}),
            ("what is true", {"kind": CriterionKind.EVIDENCE}),
            ("identify alice", {"kind": CriterionKind.IDENTITY}),
            ("fill gap", {}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "old", "content": "stale", "metadata": {"stale": True}}]),
            (1, [{"source": "doc", "content": "ambiguous", "metadata": {"ambiguous": True}}]),
            (2, [{"source": "db", "content": "unverified"}]),
            (3, []),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_STALE
        assert len(packet.blockers) == 4


# ─── tests: ambiguity ───────────────────────────────────────────────────


class TestAmbiguity:
    def test_ambiguous_produces_blocked_ambiguous(self):
        intent = _intent()
        target = create_target(intent, ("what is true",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "unclear", "metadata": {"ambiguous": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_AMBIGUOUS

    def test_ambiguity_blocker_includes_criterion_ids(self):
        intent = _intent()
        target = create_target(intent, ("what is true",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "unclear", "metadata": {"ambiguous": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_AMBIGUOUS
        ]
        assert len(blks) == 1
        assert blks[0].affected_criterion_ids

    def test_ambiguity_dominates_missing_disc_and_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("what is true", {"kind": CriterionKind.EVIDENCE}),
            ("identify alice", {"kind": CriterionKind.IDENTITY}),
            ("fill gap", {}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "ambiguous", "metadata": {"ambiguous": True}}]),
            (1, [{"source": "db", "content": "unverified"}]),
            (2, []),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_AMBIGUOUS
        assert len(packet.blockers) == 3


# ─── tests: missing discriminator ───────────────────────────────────────


class TestMissingDiscriminator:
    def test_missing_disc_produces_blocked_missing_discriminator(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "alice"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR

    def test_missing_disc_blocker_includes_missing_evidence(self):
        intent = _intent()
        target = _target(intent, [(
            "identify alice",
            {"kind": CriterionKind.IDENTITY},
        )])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "alice"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR
        ]
        assert len(blks) == 1
        assert blks[0].affected_criterion_ids
        assert blks[0].evidence_candidate_ids

    def test_missing_disc_dominates_insufficient(self):
        intent = _intent()
        target = _target(intent, [
            ("identify alice", {"kind": CriterionKind.IDENTITY}),
            ("fill gap", {}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "alice"}]),
            (1, []),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR
        assert len(packet.blockers) == 2


# ─── tests: insufficient evidence ───────────────────────────────────────


class TestInsufficientEvidence:
    def test_unresolved_required_produces_blocked_insufficient(self):
        intent = _intent()
        target = create_target(intent, ("find answer",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE
        assert seed.unresolved_criterion_ids

    def test_retrieve_more_without_detail_produces_insufficient(self):
        intent = _intent()
        target = create_target(intent, ("find answer",))
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state in (
            AnswerReadinessState.NOT_READY,
            AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE,
        )

    def test_ask_user_without_discriminator_produces_insufficient_blocker(self):
        """ASK_USER from required-insufficient with clean retrieval paths.

        Required criterion retrieves candidates but none match the expected
        evidence kind, so the step completes (no retrieval issues) yet the
        criterion stays insufficient -> ASK_USER next action, and readiness
        maps the unresolved required criterion to its typed blocker.
        """
        intent = _intent()
        target = _target(intent, [("find matching evidence", {})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data", "evidence_kind": "other"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        assert seed.next_action == UnderstandingNextAction.ASK_USER
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE

    def test_required_satisfied_optional_unresolved_is_ready(self):
        """Required-complete targets are answer-ready; optional gaps are
        refinements, not blockers (reported in seed gap lists)."""
        intent = _intent()
        target = _target(intent, [
            ("identify alice", {"kind": CriterionKind.IDENTITY}),
            ("identify bob", {"required": False, "kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "alice", "metadata": {"disambiguated": True}}]),
            (1, [{"source": "db2", "content": "bob"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        assert seed.next_action == UnderstandingNextAction.ANSWER_READY
        # Optional missing-discriminator remains visible as a reported gap.
        assert seed.missing_discriminator_criterion_ids
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.READY


class TestNoActionAndWait:
    def test_no_action_produces_no_action(self):
        seed = _manual_seed(
            next_action=UnderstandingNextAction.NO_ACTION,
            reason="No criteria",
        )
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.NO_ACTION
        assert not packet.answer_ingredients
        assert not packet.blockers

    def test_no_action_does_not_mask_blockers(self):
        criterion = _make_criterion_seed(
            criterion_id="criterion_contradiction",
            required=True,
            state=SufficiencyState.CONTRADICTORY,
            candidate_ids=("rcand_bad",),
            binding_ids=("rbind_bad",),
            unresolved_reason="contradiction present",
        )
        evidence = _make_evidence_seed(
            candidate_id="rcand_bad",
            criterion_ids=("criterion_contradiction",),
            binding_ids=("rbind_bad",),
            source_reference="src_bad",
        )
        seed = _manual_seed(
            next_action=UnderstandingNextAction.NO_ACTION,
            criterion_seeds=(criterion,),
            evidence_seeds=(evidence,),
            contradictory_criterion_ids=("criterion_contradiction",),
            unresolved_criterion_ids=("criterion_contradiction",),
        )

        packet = _packetify(seed)

        assert packet.readiness_state == AnswerReadinessState.BLOCKED_CONTRADICTION

    def test_wait_produces_not_ready(self):
        intent = _intent()
        target = _target(intent, [("optional note", {"required": False})])
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        assert seed.next_action == UnderstandingNextAction.WAIT
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.NOT_READY


# ─── tests: optional-only ───────────────────────────────────────────────


class TestOptionalOnly:
    def test_optional_only_ready_when_all_satisfied(self):
        intent = _intent()
        target = _target(intent, [("optional note", {"required": False})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "data"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.READY

    def test_optional_only_unresolved_is_not_ready(self):
        intent = _intent()
        target = _target(intent, [("optional note", {"required": False})])
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state != AnswerReadinessState.READY


# ─── tests: alternative groups ──────────────────────────────────────────


class TestAlternativeGroups:
    def test_alt_group_satisfied_can_be_ready(self):
        intent = _intent()
        target = _target(intent, [
            ("alice identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
            ("bob identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "alice", "metadata": {"disambiguated": True}}]),
            (1, []),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state == AnswerReadinessState.READY

    def test_alt_group_unresolved_is_not_ready(self):
        intent = _intent()
        target = _target(intent, [
            ("alice identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
            ("bob identity", {"kind": CriterionKind.IDENTITY, "alternative_group": "who"}),
        ])
        plan = plan_retrieval(target)
        table = _table(plan, (0, []), (1, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state != AnswerReadinessState.READY


# ─── tests: blocking criteria ───────────────────────────────────────────


class TestBlockingCriteria:
    def test_blocking_unresolved_prevents_ready(self):
        intent = _intent()
        target = _target(intent, [("must be true", {"blocking": True})])
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        assert packet.readiness_state != AnswerReadinessState.READY

    def test_blocking_contradiction_produces_contradiction_blocker(self):
        intent = _intent()
        target = _target(intent, [("must be true", {"kind": CriterionKind.CONSISTENCY, "blocking": True})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        blks = [
            b for b in packet.blockers
            if b.blocker_state == AnswerReadinessState.BLOCKED_CONTRADICTION
        ]
        assert blks
        assert packet.readiness_state == AnswerReadinessState.BLOCKED_CONTRADICTION


# ─── tests: no ingredients from blockers ───────────────────────────────


class TestNoIngredientsFromBlockers:
    def _build_packet(self, kind: CriterionKind, **meta):
        intent = _intent()
        target = _target(intent, [("test", {"kind": kind})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "src", "content": "data", "metadata": dict(meta)}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        return _packetify(seed), seed

    def test_no_ingredient_from_contradictory(self):
        packet, seed = self._build_packet(
            CriterionKind.UNSPECIFIED, contradicts=True
        )
        crit_id = seed.criterion_seeds[0].criterion_id
        assert all(i.criterion_id != crit_id for i in packet.answer_ingredients)

    def test_no_ingredient_from_stale(self):
        packet, seed = self._build_packet(
            CriterionKind.TEMPORAL, stale=True
        )
        crit_id = seed.criterion_seeds[0].criterion_id
        assert all(i.criterion_id != crit_id for i in packet.answer_ingredients)

    def test_no_ingredient_from_ambiguous(self):
        packet, seed = self._build_packet(
            CriterionKind.EVIDENCE, ambiguous=True
        )
        crit_id = seed.criterion_seeds[0].criterion_id
        assert all(i.criterion_id != crit_id for i in packet.answer_ingredients)

    def test_no_ingredient_from_missing_discriminator(self):
        packet, seed = self._build_packet(
            CriterionKind.IDENTITY
        )
        crit_id = seed.criterion_seeds[0].criterion_id
        assert all(i.criterion_id != crit_id for i in packet.answer_ingredients)

    def test_no_ingredient_from_insufficient(self):
        intent = _intent()
        target = _target(intent, [("find answer", {})])
        plan = plan_retrieval(target)
        table = _table(plan, (0, []))
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        packet = _packetify(seed)
        for ing in packet.answer_ingredients:
            assert ing.sufficiency_state == SufficiencyState.SUFFICIENT


# ─── tests: unbound evidence ────────────────────────────────────────────


class TestUnboundEvidence:
    def test_unbound_evidence_not_in_ingredients(self):
        intent = _intent()
        target = _target(intent, [("find answer", {})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "answer"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        unbound_es = _make_evidence_seed(
            candidate_id="rcand_unbound",
            criterion_ids=(),
            source_reference="orphan",
        )
        seed_with_unbound = RetrievalUnderstandingSeed(
            seed_id=seed.seed_id,
            target_id=seed.target_id,
            target_objective=seed.target_objective,
            target_state=seed.target_state,
            understanding_report_id=seed.understanding_report_id,
            plan_id=seed.plan_id,
            run_id=seed.run_id,
            sufficiency_report_id=seed.sufficiency_report_id,
            next_action=seed.next_action,
            reason=seed.reason,
            satisfied_criterion_ids=seed.satisfied_criterion_ids,
            unresolved_criterion_ids=seed.unresolved_criterion_ids,
            contradictory_criterion_ids=seed.contradictory_criterion_ids,
            stale_criterion_ids=seed.stale_criterion_ids,
            ambiguous_criterion_ids=seed.ambiguous_criterion_ids,
            missing_discriminator_criterion_ids=seed.missing_discriminator_criterion_ids,
            criterion_seeds=seed.criterion_seeds,
            evidence_seeds=tuple(list(seed.evidence_seeds) + [unbound_es]),
            failed_step_ids=seed.failed_step_ids,
            empty_step_ids=seed.empty_step_ids,
            modes_attempted=seed.modes_attempted,
            trace=seed.trace,
        )
        packet = _packetify(seed_with_unbound)
        all_ing_cands = set()
        for ing in packet.answer_ingredients:
            all_ing_cands.update(ing.evidence_candidate_ids)
        assert "rcand_unbound" not in all_ing_cands

    def test_unbound_evidence_not_in_required_trace_ids(self):
        intent = _intent()
        target = _target(intent, [("find answer", {})])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "db", "content": "answer"}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))

        unbound_es = _make_evidence_seed(
            candidate_id="rcand_unbound",
            criterion_ids=(),
            source_reference="orphan",
            trace=SeedTrace(
                target_id="target_manual",
                candidate_id="rcand_unbound",
                understanding_report_id="rsrpt_manual",
            ),
        )

        seed_with_unbound = RetrievalUnderstandingSeed(
            seed_id=seed.seed_id,
            target_id=seed.target_id,
            target_objective=seed.target_objective,
            target_state=seed.target_state,
            understanding_report_id=seed.understanding_report_id,
            plan_id=seed.plan_id,
            run_id=seed.run_id,
            sufficiency_report_id=seed.sufficiency_report_id,
            next_action=seed.next_action,
            reason=seed.reason,
            satisfied_criterion_ids=seed.satisfied_criterion_ids,
            unresolved_criterion_ids=seed.unresolved_criterion_ids,
            contradictory_criterion_ids=seed.contradictory_criterion_ids,
            stale_criterion_ids=seed.stale_criterion_ids,
            ambiguous_criterion_ids=seed.ambiguous_criterion_ids,
            missing_discriminator_criterion_ids=seed.missing_discriminator_criterion_ids,
            criterion_seeds=seed.criterion_seeds,
            evidence_seeds=tuple(list(seed.evidence_seeds) + [unbound_es]),
            failed_step_ids=seed.failed_step_ids,
            empty_step_ids=seed.empty_step_ids,
            modes_attempted=seed.modes_attempted,
            trace=seed.trace,
        )

        packet = _packetify(seed_with_unbound)

        assert "rcand_unbound" not in packet.required_trace_ids


# ─── tests: determinism ─────────────────────────────────────────────────


class TestDeterminism:
    def test_packet_id_deterministic(self):
        _, _, seed = _ready_target()
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        assert p1.packet_id == p2.packet_id
        assert p1.packet_id.startswith(ARPKT_PREFIX)

    def test_ingredient_ids_deterministic(self):
        _, _, seed = _ready_target()
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        ids1 = tuple(i.ingredient_id for i in p1.answer_ingredients)
        ids2 = tuple(i.ingredient_id for i in p2.answer_ingredients)
        assert ids1 == ids2
        for iid in ids1:
            assert iid.startswith(ARING_PREFIX)

    def test_blocker_ids_deterministic(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        ids1 = tuple(b.blocker_id for b in p1.blockers)
        ids2 = tuple(b.blocker_id for b in p2.blockers)
        assert ids1 == ids2
        for bid in ids1:
            assert bid.startswith(ARBLK_PREFIX)

    def test_ingredient_ordering_deterministic(self):
        _, _, seed = _ready_target()
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        ids1 = tuple(i.criterion_id for i in p1.answer_ingredients)
        ids2 = tuple(i.criterion_id for i in p2.answer_ingredients)
        assert ids1 == ids2
        assert ids1 == tuple(sorted(ids1))

    def test_blocker_ordering_deterministic(self):
        intent = _intent()
        target = _target(intent, [
            ("determine ownership", {}),
            ("when did it happen", {"kind": CriterionKind.TEMPORAL}),
        ])
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
            (1, [{"source": "old", "content": "stale", "metadata": {"stale": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        states1 = tuple(b.blocker_state for b in p1.blockers)
        states2 = tuple(b.blocker_state for b in p2.blockers)
        assert states1 == states2
        assert states1 == tuple(sorted(states1, key=str))

    def test_trace_ordering_deterministic(self):
        _, _, seed = _ready_target()
        p1 = _packetify(seed)
        p2 = _packetify(seed)
        assert p1.required_trace_ids == p2.required_trace_ids
        for ing1, ing2 in zip(p1.answer_ingredients, p2.answer_ingredients):
            assert ing1.trace_references == ing2.trace_references


# ─── tests: no mutation ─────────────────────────────────────────────────


class TestNoMutation:
    def test_packet_does_not_mutate_seed(self):
        _, _, seed = _ready_target()
        original_satisfied = seed.satisfied_criterion_ids
        original_criterion_seeds = seed.criterion_seeds
        original_evidence_seeds = seed.evidence_seeds
        _packetify(seed)
        assert seed.satisfied_criterion_ids == original_satisfied
        assert seed.criterion_seeds == original_criterion_seeds
        assert seed.evidence_seeds == original_evidence_seeds

    def test_packet_does_not_mutate_criterion_seeds(self):
        intent = _intent()
        target = create_target(intent, ("determine ownership",))
        plan = plan_retrieval(target)
        table = _table(
            plan,
            (0, [{"source": "doc", "content": "contradiction", "metadata": {"contradicts": True}}]),
        )
        _, _, _, _, seed = _full_pipeline(target, plan, _Adapter(table))
        original = tuple(seed.criterion_seeds)
        _packetify(seed)
        assert tuple(seed.criterion_seeds) == original

    def test_packet_does_not_mutate_evidence_seeds(self):
        _, _, seed = _ready_target()
        original = tuple(seed.evidence_seeds)
        _packetify(seed)
        assert tuple(seed.evidence_seeds) == original


# ─── tests: serialization ───────────────────────────────────────────────


class TestSerialization:
    def test_round_trip_deterministic(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        record = answer_readiness_packet_to_record(packet)
        reconstructed = answer_readiness_packet_from_record(record)
        assert reconstructed.packet_id == packet.packet_id
        assert reconstructed.readiness_state == packet.readiness_state
        assert reconstructed.answer_ingredients == packet.answer_ingredients
        assert reconstructed.blockers == packet.blockers
        assert reconstructed.required_trace_ids == packet.required_trace_ids
        assert reconstructed.required_source_references == packet.required_source_references

    def test_round_trip_record_equality(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        r1 = answer_readiness_packet_to_record(packet)
        r2 = answer_readiness_packet_to_record(packet)
        assert r1 == r2
        rebuilt = answer_readiness_packet_from_record(r1)
        r3 = answer_readiness_packet_to_record(rebuilt)
        assert r1 == r3


# ─── tests: public API ──────────────────────────────────────────────────


class TestPublicAPI:
    def test_public_api_exported(self):
        assert build_answer_readiness_packet is not None
        assert answer_readiness_packet_from_record is not None
        assert answer_readiness_packet_to_record is not None
        assert AnswerReadinessState.READY is not None
        assert ARPKT_PREFIX == "arpkt_"
        assert ARING_PREFIX == "aring_"
        assert ARBLK_PREFIX == "arblk_"


# ─── tests: compactness ─────────────────────────────────────────────────


class TestCompactness:
    def test_packet_does_not_include_raw_candidate_content(self):
        _, _, seed = _ready_target()
        packet = _packetify(seed)
        record = answer_readiness_packet_to_record(packet)
        record_str = str(record)
        assert "content_reference" not in record_str
        assert "excerpt" not in record_str
        assert "Alice" not in record_str
        assert "employee record" not in record_str
