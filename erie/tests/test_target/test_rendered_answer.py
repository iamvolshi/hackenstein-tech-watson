"""Tests for ERIE-012 — final answer rendering boundary."""

from __future__ import annotations

from erie.target import (
    create_intent,
    create_target,
)
from erie.target.retrieval import (
    RANS_PREFIX,
    RenderedAnswerState,
    bind_evidence_to_criteria,
    build_answer_readiness_packet,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    build_supported_answer_draft,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    plan_retrieval,
    render_supported_answer,
    rendered_answer_from_record,
    rendered_answer_to_record,
)
from erie.target.retrieval.execution import EvidenceCandidate
from erie.target.retrieval.identity import canonical_candidate_id
from erie.target.retrieval.models import RetrievalStep

# ─── helpers ────────────────────────────────────────────────────────────


class _Adapter:
    def __init__(self, table=None):
        self._table = table or {}

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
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


def _ready_draft():
    intent = create_intent("resolve alice's employer")
    target = create_target(intent, ("identify alice", "confirm role"))
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "db", "content": "Alice"}]),
        (1, [{"source": "doc", "content": "employee record"}]),
    )
    run = execute_retrieval_plan(plan, _Adapter(table))
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    packet = build_answer_readiness_packet(seed)
    return build_supported_answer_draft(packet)


def _blocked_draft():
    intent = create_intent("resolve alice's employer")
    target = create_target(intent, ("determine ownership",))
    plan = plan_retrieval(target)
    table = _table(
        plan,
        (0, [{"source": "doc", "content": "conflict", "metadata": {"contradicts": True}}]),
    )
    run = execute_retrieval_plan(plan, _Adapter(table))
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    packet = build_answer_readiness_packet(seed)
    return build_supported_answer_draft(packet)


# ─── tests ──────────────────────────────────────────────────────────────


class TestReadyRendering:
    def test_ready_draft_renders_answered(self):
        draft = _ready_draft()
        answer = render_supported_answer(draft)
        assert answer.state == RenderedAnswerState.ANSWERED

    def test_text_uses_only_fragment_text(self):
        draft = _ready_draft()
        answer = render_supported_answer(draft)
        assert answer.text == "\n".join(f.text for f in draft.fragments)

    def test_refs_preserved_and_deduplicated(self):
        draft = _ready_draft()
        answer = render_supported_answer(draft)
        expected_sources = sorted(
            {s for f in draft.fragments for s in f.source_references}
        )
        expected_traces = sorted(
            {t for f in draft.fragments for t in f.trace_references}
        )
        assert answer.source_refs == tuple(expected_sources)
        assert answer.trace_refs == tuple(expected_traces)
        assert answer.fragment_ids == tuple(
            f.fragment_id for f in draft.fragments
        )


class TestBlockedRendering:
    def test_blocked_draft_renders_cannot_answer(self):
        draft = _blocked_draft()
        answer = render_supported_answer(draft)
        assert answer.state == RenderedAnswerState.CANNOT_ANSWER
        assert answer.text.startswith("Cannot answer from the available evidence:")
        assert answer.cannot_answer_reason_ids == tuple(
            r.reason_id for r in draft.cannot_answer_reasons
        )
        assert not answer.fragment_ids

    def test_cannot_answer_without_reasons_preserves_available_refs(self):
        from dataclasses import replace

        from erie.target.retrieval import SupportedAnswerDraftState

        draft = replace(
            _ready_draft(),
            state=SupportedAnswerDraftState.CANNOT_ANSWER,
            fragments=(),
            cannot_answer_reasons=(),
            reason="optional evidence still unresolved",
        )

        answer = render_supported_answer(draft)

        assert answer.state == RenderedAnswerState.CANNOT_ANSWER
        assert answer.source_refs == draft.required_source_references
        assert answer.trace_refs == draft.required_trace_ids

    def test_ready_without_fragments_preserves_available_refs(self):
        from dataclasses import replace

        draft = replace(
            _ready_draft(),
            fragments=(),
        )

        answer = render_supported_answer(draft)

        assert answer.state == RenderedAnswerState.CANNOT_ANSWER
        assert answer.reason == "Draft was ready but contained no supported fragments."
        assert answer.source_refs == draft.required_source_references
        assert answer.trace_refs == draft.required_trace_ids


class TestNoActionRendering:
    def test_no_action_draft_renders_no_action(self):
        draft = _blocked_draft()
        # Construct a NO_ACTION draft directly from the blocked draft's packet shape.
        from dataclasses import replace

        from erie.target.retrieval import SupportedAnswerDraftState

        no_action_draft = replace(
            draft,
            state=SupportedAnswerDraftState.NO_ACTION,
            fragments=(),
            cannot_answer_reasons=(),
        )
        answer = render_supported_answer(no_action_draft)
        assert answer.state == RenderedAnswerState.NO_ACTION
        assert answer.text == "No answer action is available."

    def test_no_action_preserves_available_refs(self):
        from dataclasses import replace

        from erie.target.retrieval import SupportedAnswerDraftState

        draft = replace(
            _blocked_draft(),
            state=SupportedAnswerDraftState.NO_ACTION,
            fragments=(),
            cannot_answer_reasons=(),
        )
        answer = render_supported_answer(draft)
        # Available refs on the draft must be preserved, not dropped.
        assert answer.source_refs == draft.required_source_references
        assert answer.trace_refs == draft.required_trace_ids


class TestDeterminismAndContract:
    def test_answer_id_deterministic(self):
        draft = _ready_draft()
        a1 = render_supported_answer(draft)
        a2 = render_supported_answer(draft)
        assert a1.answer_id == a2.answer_id
        assert a1.answer_id.startswith(RANS_PREFIX)

    def test_no_mutation(self):
        draft = _ready_draft()
        before = (draft.fragments, draft.cannot_answer_reasons)
        render_supported_answer(draft)
        assert (draft.fragments, draft.cannot_answer_reasons) == before

    def test_round_trip(self):
        draft = _ready_draft()
        answer = render_supported_answer(draft)
        rebuilt = rendered_answer_from_record(rendered_answer_to_record(answer))
        assert rebuilt == answer

    def test_public_api_exported(self):
        assert render_supported_answer is not None
        assert rendered_answer_to_record is not None
        assert rendered_answer_from_record is not None
        assert RANS_PREFIX == "rans_"
