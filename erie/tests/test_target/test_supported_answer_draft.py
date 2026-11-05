"""Tests for ERIE-011 — supported answer draft construction."""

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
    SADFT_PREFIX,
    SAFRG_PREFIX,
    SAREA_PREFIX,
    AnswerReadinessPacket,
    AnswerReadinessState,
    RetrievalUnderstandingSeed,
    SeedTrace,
    UnderstandingNextAction,
    bind_evidence_to_criteria,
    build_answer_readiness_packet,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    build_supported_answer_draft,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    plan_retrieval,
    supported_answer_draft_from_record,
    supported_answer_draft_to_record,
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
    """Run plan → execute → bind → suffice → understand → seed → packet."""
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    packet = build_answer_readiness_packet(seed)
    return packet


def _ready_packet():
    """Two satisfied criteria → READY packet."""
    intent = _intent()
    target = create_target(intent, ("identify alice", "confirm role"))
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "db", "content": "Alice"}]),
        (1, [{"source": "doc", "content": "employee record"}]),
    )
    return _full_pipeline(target, plan, _Adapter(table))


def _contradiction_packet():
    """A target with contradicting evidence on a required criterion."""
    intent = _intent()
    target = create_target(intent, ("determine ownership",))
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "doc", "content": "conflict", "metadata": {"contradicts": True}}]),
    )
    return _full_pipeline(target, plan, _Adapter(table))


def _stale_packet():
    """A temporal criterion with stale evidence."""
    intent = _intent()
    target = _target(intent, [(
        "when did it happen",
        {"kind": CriterionKind.TEMPORAL},
    )])
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "old", "content": "stale", "metadata": {"stale": True}}]),
    )
    return _full_pipeline(target, plan, _Adapter(table))


def _not_ready_packet():
    """Optional-only unresolved target → ASK_USER → NOT_READY."""
    intent = _intent()
    target = _target(intent, [(
        "nice to have",
        {"required": False},
    )])
    plan = plan_retrieval(target)
    table = _table(plan, (0, []))
    return _full_pipeline(target, plan, _Adapter(table))


def _no_action_packet():
    """A manually-built packet with NO_ACTION state."""
    seed = RetrievalUnderstandingSeed(
        seed_id="rseed_noaction",
        target_id="target_test",
        target_objective="test",
        target_state=TargetState.UNKNOWN,
        understanding_report_id="rsrpt_test",
        plan_id="rplan_test",
        run_id="rrun_test",
        sufficiency_report_id="rsuff_test",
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
        trace=SeedTrace(target_id="target_test", understanding_report_id="rsrpt_test"),
    )
    return AnswerReadinessPacket(
        packet_id="arpkt_test",
        seed_id=seed.seed_id,
        target_id=seed.target_id,
        target_objective=seed.target_objective,
        understanding_report_id="rsrpt_test",
        next_action=seed.next_action,
        reason=seed.reason,
        readiness_state=AnswerReadinessState.NO_ACTION,
        answer_ingredients=(),
        blockers=(),
        required_trace_ids=("rsrpt_test",),
        required_source_references=(),
        satisfied_criterion_ids=(),
        unresolved_criterion_ids=(),
    )


# ─── tests ──────────────────────────────────────────────────────────────


class TestDraftReady:
    """Primary success path: READY packet → DRAFT_READY with fragments."""

    def test_ready_packet_produces_draft_ready(self):
        packet = _ready_packet()
        draft = build_supported_answer_draft(packet)
        assert draft.state.value == "draft_ready"

    def test_ready_draft_creates_fragments_from_ingredients(self):
        packet = _ready_packet()
        draft = build_supported_answer_draft(packet)
        assert len(draft.fragments) == len(packet.answer_ingredients)
        assert len(draft.fragments) == 2

    def test_fragment_carries_traceability(self):
        packet = _ready_packet()
        draft = build_supported_answer_draft(packet)
        for frag in draft.fragments:
            assert frag.fragment_id
            assert frag.criterion_id
            assert frag.evidence_candidate_ids
            assert frag.binding_ids
            assert frag.source_references
            assert frag.trace_references
            assert frag.text  # metadata-derived summary, never raw content

    def test_fragment_text_deterministic(self):
        packet = _ready_packet()
        text1 = [f.text for f in build_supported_answer_draft(packet).fragments]
        text2 = [f.text for f in build_supported_answer_draft(packet).fragments]
        assert text1 == text2

    def test_fragment_text_no_raw_candidate_content(self):
        packet = _ready_packet()
        draft = build_supported_answer_draft(packet)
        for frag in draft.fragments:
            # Raw content like "Alice" or "employee record" must not appear
            for raw in ("Alice", "employee record", "db", "doc"):
                assert raw not in frag.text


class TestCannotAnswer:
    """Primary blocker paths: blocked packets produce cannot-answer drafts."""

    def test_contradiction_produces_blocked_state_and_reason(self):
        packet = _contradiction_packet()
        draft = build_supported_answer_draft(packet)
        assert draft.state.value == "blocked_contradiction"
        assert len(draft.cannot_answer_reasons) == 1
        reason = draft.cannot_answer_reasons[0]
        assert reason.reason_id.startswith(SAREA_PREFIX)
        assert reason.affected_criterion_ids
        assert reason.evidence_candidate_ids
        assert not draft.fragments  # no fragments from a blocker

    def test_stale_produces_blocked_state_and_reason(self):
        packet = _stale_packet()
        draft = build_supported_answer_draft(packet)
        assert draft.state.value == "blocked_stale"
        assert len(draft.cannot_answer_reasons) == 1

    def test_blocker_ids_present(self):
        packet = _contradiction_packet()
        draft = build_supported_answer_draft(packet)
        for r in draft.cannot_answer_reasons:
            assert r.blocker_ids

    def test_not_ready_produces_cannot_answer(self):
        packet = _not_ready_packet()
        draft = build_supported_answer_draft(packet)
        assert draft.state.value == "cannot_answer"
        # No typed blockers → cannot_answer_reasons is empty;
        # the packet's reason is preserved as a fallback.
        assert not draft.fragments

    def test_no_action_produces_no_action(self):
        packet = _no_action_packet()
        draft = build_supported_answer_draft(packet)
        assert draft.state.value == "no_action"
        assert not draft.fragments
        assert not draft.cannot_answer_reasons


class TestDeterminism:
    """IDs and ordering are deterministic."""

    def test_draft_id_deterministic(self):
        p = _ready_packet()
        assert build_supported_answer_draft(p).draft_id == build_supported_answer_draft(p).draft_id
        assert build_supported_answer_draft(p).draft_id.startswith(SADFT_PREFIX)

    def test_fragment_ids_deterministic(self):
        p = _ready_packet()
        f1 = build_supported_answer_draft(p).fragments
        f2 = build_supported_answer_draft(p).fragments
        assert [f.fragment_id for f in f1] == [f.fragment_id for f in f2]
        assert all(f.fragment_id.startswith(SAFRG_PREFIX) for f in f1)

    def test_fragment_ordering_deterministic(self):
        p = _ready_packet()
        f1 = build_supported_answer_draft(p).fragments
        f2 = build_supported_answer_draft(p).fragments
        assert [f.criterion_id for f in f1] == [f.criterion_id for f in f2]


class TestNoMutation:
    """Draft construction must not mutate the packet."""

    def test_packet_unchanged(self):
        packet = _ready_packet()
        orig_state = packet.readiness_state
        orig_ingredients = packet.answer_ingredients
        orig_blockers = packet.blockers
        build_supported_answer_draft(packet)
        assert packet.readiness_state == orig_state
        assert packet.answer_ingredients == orig_ingredients
        assert packet.blockers == orig_blockers


class TestSerialization:
    """Serialization round-trip is deterministic."""

    def test_round_trip(self):
        packet = _ready_packet()
        draft = build_supported_answer_draft(packet)
        rec = supported_answer_draft_to_record(draft)
        rebuilt = supported_answer_draft_from_record(rec)
        assert rebuilt.draft_id == draft.draft_id
        assert rebuilt.state == draft.state
        assert len(rebuilt.fragments) == len(draft.fragments)
        assert len(rebuilt.cannot_answer_reasons) == len(draft.cannot_answer_reasons)


class TestPublicAPI:
    """Public API is exported."""

    def test_exported(self):
        assert build_supported_answer_draft is not None
        assert supported_answer_draft_to_record is not None
        assert supported_answer_draft_from_record is not None
        assert SADFT_PREFIX == "sadft_"
        assert SAFRG_PREFIX == "safrg_"
        assert SAREA_PREFIX == "sarea_"
