"""Tests for ERIE-013 — answer trace export boundary."""

from __future__ import annotations

from dataclasses import replace

from erie.target import create_intent, create_target
from erie.target.retrieval import (
    ATEXP_PREFIX,
    AnswerTraceExportState,
    SupportedAnswerDraftState,
    answer_trace_export_from_record,
    answer_trace_export_to_record,
    bind_evidence_to_criteria,
    build_answer_readiness_packet,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    build_supported_answer_draft,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    export_answer_trace,
    plan_retrieval,
    render_supported_answer,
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


def _answer(state="ready"):
    intent = create_intent("resolve alice's employer")
    target = create_target(intent, ("identify alice", "confirm role"))
    plan = plan_retrieval(target)
    if state == "ready":
        items = (
            (0, [{"source": "db", "content": "Alice"}]),
            (1, [{"source": "doc", "content": "employee record"}]),
        )
    else:  # contradiction
        items = (
            (0, [{"source": "doc", "content": "conflict", "metadata": {"contradicts": True}}]),
            (1, [{"source": "doc", "content": "record"}]),
        )
    table = {plan.steps[i].step_id: x for i, x in items}
    run = execute_retrieval_plan(plan, _Adapter(table))
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    packet = build_answer_readiness_packet(seed)
    draft = build_supported_answer_draft(packet)
    if state == "no_action":
        draft = replace(
            draft,
            state=SupportedAnswerDraftState.NO_ACTION,
            fragments=(),
            cannot_answer_reasons=(),
        )
    return render_supported_answer(draft)


# ─── tests ──────────────────────────────────────────────────────────────


class TestAnsweredExport:
    def test_answered_export_preserves_ids(self):
        answer = _answer("ready")
        export = export_answer_trace(answer)
        assert export.state == AnswerTraceExportState.ANSWERED
        assert export.answer_id == answer.answer_id
        assert export.draft_id == answer.draft_id
        assert export.target_id == answer.target_id
        assert export.packet_id == answer.packet_id
        assert export.retrieval_seed_id == answer.retrieval_seed_id
        assert export.understanding_report_id == answer.understanding_report_id

    def test_answered_export_preserves_refs(self):
        answer = _answer("ready")
        export = export_answer_trace(answer)
        assert export.fragment_ids == answer.fragment_ids
        assert export.source_refs == answer.source_refs
        assert export.trace_refs == answer.trace_refs
        assert export.text == answer.text


class TestCannotAnswerExport:
    def test_cannot_answer_export_preserves_reasons(self):
        answer = _answer("blocked")
        export = export_answer_trace(answer)
        assert export.state == AnswerTraceExportState.CANNOT_ANSWER
        assert export.cannot_answer_reason_ids == answer.cannot_answer_reason_ids
        assert export.cannot_answer_reason_ids
        assert export.reason == answer.reason
        assert not export.fragment_ids


class TestNoActionExport:
    def test_no_action_export_preserves_state(self):
        answer = _answer("no_action")
        export = export_answer_trace(answer)
        assert export.state == AnswerTraceExportState.NO_ACTION
        assert export.answer_id == answer.answer_id


class TestContract:
    def test_export_id_deterministic(self):
        answer = _answer("ready")
        e1 = export_answer_trace(answer)
        e2 = export_answer_trace(answer)
        assert e1.export_id == e2.export_id
        assert e1.export_id.startswith(ATEXP_PREFIX)

    def test_no_mutation(self):
        answer = _answer("ready")
        before = (
            answer.source_refs,
            answer.trace_refs,
            answer.fragment_ids,
        )
        export_answer_trace(answer)
        assert (
            answer.source_refs,
            answer.trace_refs,
            answer.fragment_ids,
        ) == before

    def test_round_trip(self):
        answer = _answer("ready")
        export = export_answer_trace(answer)
        rebuilt = answer_trace_export_from_record(
            answer_trace_export_to_record(export)
        )
        assert rebuilt == export

    def test_public_api_exported(self):
        assert export_answer_trace is not None
        assert answer_trace_export_to_record is not None
        assert answer_trace_export_from_record is not None
        assert ATEXP_PREFIX == "atexp_"
