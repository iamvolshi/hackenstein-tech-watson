"""Tests for ERIE-006 — retrieval execution and evidence binding."""

from __future__ import annotations

import pytest

from erie.target import (
    CriterionEvaluation,
    CriterionKind,
    CriterionStatus,
    add_target,
    create_criterion,
    create_intent,
    create_target,
    create_workspace,
    evaluate,
)
from erie.target.identity import canonical_target_id
from erie.target.retrieval import (
    PlanState,
    RunState,
    StepResultState,
    bind_evidence_to_criteria,
    canonical_run_id,
    execute_retrieval_plan,
    plan_retrieval,
)
from erie.target.retrieval.adapter import RetrievalAdapter, RetrievalError
from erie.target.retrieval.execution import (
    EvidenceCandidate,
    _candidate_from_record,
    _candidate_to_record,
)
from erie.target.retrieval.identity import canonical_binding_id
from erie.target.retrieval.models import RetrievalStep

# ─── helpers ────────────────────────────────────────────────────────────

def _intent(desc: str = "resolve alice's employer"):
    return create_intent(desc)


def _criterion(intent, desc: str, *, target_id: str | None = None, **kw):
    tid = target_id if target_id is not None else intent.intent_id
    return create_criterion(desc, target_id=tid, **kw)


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


def _eval(cid: str, status: CriterionStatus, missing=(), refs=()):
    return CriterionEvaluation(
        criterion_id=cid,
        status=status,
        missing_evidence=tuple(missing),
        evidence_references=tuple(refs),
    )


class _InMemoryAdapter:
    """Adapter that returns predetermined candidates per step_id."""

    def __init__(self, table: dict[str, list[EvidenceCandidate]]):
        self._table = table

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        return list(self._table.get(step.step_id, []))


class _FailingAdapter:
    """Adapter that always fails."""

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        raise RetrievalError(f"simulated failure for {step.step_id}")


def _make_candidate(
    step: RetrievalStep,
    src: str,
    content: str,
    asserts: str | None = "",
) -> EvidenceCandidate:
    from erie.target.retrieval.identity import canonical_candidate_id

    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(step.step_id, src, content),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=src,
        content_reference=content,
        excerpt=content[:80],
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="no-assertion" if asserts is None else "test-adapter",
        metadata=(
            {} if asserts is None else {"asserts": f"{content} (fixture assertion)"}
        ),
    )


def _build(intent, criteria):
    target = create_target(intent, criteria)
    plan = plan_retrieval(target)
    return target, plan


def _satisfy(target, *statuses):
    ws = create_workspace("case-42")
    ws = add_target(ws, target)
    ws = evaluate(
        ws,
        target.target_id,
        tuple(
            _eval(c.criterion_id, s)
            for c, s in zip(target.criteria, statuses)
        ),
    )
    return ws


# ─── tests ──────────────────────────────────────────────────────────────

class TestCompletePlan:
    def test_empty_plan_produces_no_execution_work(self):
        target = create_target(
            _intent(), ("criterion a", "criterion b")
        )
        ws = _satisfy(target, CriterionStatus.SATISFIED, CriterionStatus.SATISFIED)
        plan = plan_retrieval(ws.targets[0])
        assert plan.state == PlanState.COMPLETE

        run = execute_retrieval_plan(plan, _InMemoryAdapter({}))
        assert run.state == RunState.NO_PLAN
        assert run.step_results == ()
        assert run.total_candidates == 0

    def test_pending_plan_executes_each_step(self):
        _, plan = _build(_intent(), ("identify alice", "confirm employment"))
        assert plan.state == PlanState.PENDING

        adapter = _InMemoryAdapter({
            plan.steps[0].step_id: [_make_candidate(plan.steps[0], "src_a", "Alice Smith")],
            plan.steps[1].step_id: [_make_candidate(plan.steps[1], "src_b", "Employment")],
        })
        run = execute_retrieval_plan(plan, adapter)
        assert run.state == RunState.COMPLETE
        assert len(run.step_results) == 2
        for result in run.step_results:
            assert result.state == StepResultState.COMPLETE
            assert len(result.candidates) == 1
        assert run.total_candidates == 2

    def test_adapter_receives_exact_step(self):
        _, plan = _build(_intent(), ("identify alice",))
        received: list[RetrievalStep] = []

        class _Spy:
            def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
                received.append(step)
                return []

        execute_retrieval_plan(plan, _Spy())  # type: ignore[arg-type]
        assert len(received) == 1
        r = received[0]
        assert r.step_id == plan.steps[0].step_id
        assert r.target_id == plan.steps[0].target_id
        assert r.mode == plan.steps[0].mode
        assert r.criterion_ids == plan.steps[0].criterion_ids

    def test_empty_adapter_result_produces_empty_step_result(self):
        _, plan = _build(_intent(), ("identify alice",))
        run = execute_retrieval_plan(plan, _InMemoryAdapter({}))
        assert run.state == RunState.COMPLETE
        assert run.step_results[0].state == StepResultState.EMPTY
        assert run.step_results[0].candidates == ()
        assert run.empty_count == 1
        assert run.total_candidates == 0

    def test_candidates_preserve_traceable_fields(self):
        _, plan = _build(_intent(), ("identify alice",))
        step = plan.steps[0]
        adapter = _InMemoryAdapter({
            step.step_id: [_make_candidate(step, "src_a", "Alice found")],
        })
        run = execute_retrieval_plan(plan, adapter)
        c = run.step_results[0].candidates[0]
        assert c.target_id == step.target_id
        assert c.plan_id == step.plan_id
        assert c.step_id == step.step_id
        assert c.retrieval_mode == step.mode.value
        assert c.provenance == "test-adapter"

    def test_candidate_id_is_deterministic(self):
        _, plan = _build(_intent(), ("identify alice",))
        step = plan.steps[0]
        a = _make_candidate(step, "src", "content")
        b = _make_candidate(step, "src", "content")
        assert a.candidate_id == b.candidate_id
        assert a.candidate_id.startswith("rcand_")


class TestBinding:
    def test_candidates_bind_back_to_step_criterion_ids(self):
        _, plan = _build(_intent(), ("identify alice",))
        step = plan.steps[0]
        adapter = _InMemoryAdapter({
            step.step_id: [_make_candidate(step, "src_a", "Alice")],
        })
        run = execute_retrieval_plan(plan, adapter)
        bindings = bind_evidence_to_criteria(plan, run)
        assert len(bindings) == 1
        assert bindings[0].criterion_id in step.criterion_ids
        assert bindings[0].step_id == step.step_id
        assert bindings[0].plan_id == plan.plan_id
        assert bindings[0].target_id == step.target_id

    def test_multiple_candidates_bind_to_all_served_criteria(self):
        intent = _intent()
        target = _target(intent, [
            ("criterion a", {"kind": CriterionKind.IDENTITY}),
            ("criterion b", {"kind": CriterionKind.IDENTITY}),
        ])
        plan = plan_retrieval(target)
        assert plan.state == PlanState.PENDING

        adapter = _InMemoryAdapter({})
        for step in plan.steps:
            adapter._table[step.step_id] = [_make_candidate(step, "src", "content")]
        run = execute_retrieval_plan(plan, adapter)
        bindings = bind_evidence_to_criteria(plan, run)
        assert len(bindings) == 2

    def test_failed_step_does_not_drop_successful_results(self):
        _, plan = _build(_intent(), ("criterion a", "criterion b"))
        call_count = [0]
        adapter = _InMemoryAdapter({
            plan.steps[0].step_id: [_make_candidate(plan.steps[0], "src_a", "content a")],
        })
        original = adapter.retrieve
        def _spy(step: RetrievalStep) -> list[EvidenceCandidate]:
            call_count[0] += 1
            if call_count[0] == 2:
                raise RetrievalError("boom")
            return original(step)
        adapter.retrieve = _spy  # type: ignore[assignment]

        run = execute_retrieval_plan(plan, adapter)
        assert run.state == RunState.PARTIAL
        assert run.failed_count == 1
        assert run.total_candidates == 1
        states = [r.state for r in run.step_results]
        assert StepResultState.COMPLETE in states
        assert StepResultState.FAILED in states

        bindings = bind_evidence_to_criteria(plan, run)
        assert len(bindings) == 1

    def test_deterministic_run_id_from_plan(self):
        _, plan = _build(_intent(), ("identify alice",))
        expected = canonical_run_id(plan.plan_id)
        run = execute_retrieval_plan(plan, _InMemoryAdapter({}))
        assert run.run_id == expected

    def test_binding_id_is_deterministic(self):
        _, plan = _build(_intent(), ("identify alice",))
        step = plan.steps[0]
        adapter = _InMemoryAdapter({
            step.step_id: [_make_candidate(step, "s", "c")],
        })
        run = execute_retrieval_plan(plan, adapter)
        bindings = bind_evidence_to_criteria(plan, run)
        bid = bindings[0].binding_id
        assert bid.startswith("rbind_")
        expected = canonical_binding_id(
            bindings[0].candidate_id,
            bindings[0].criterion_id,
        )
        assert bid == expected

    def test_rejects_run_from_different_plan(self):
        _, plan = _build(_intent(), ("identify alice",))
        _, other_plan = _build(_intent("resolve bob's employer"), ("identify bob",))
        other_step = other_plan.steps[0]
        other_run = execute_retrieval_plan(
            other_plan,
            _InMemoryAdapter({
                other_step.step_id: [_make_candidate(other_step, "s", "c")],
            }),
        )

        with pytest.raises(ValueError, match="different plan"):
            bind_evidence_to_criteria(plan, other_run)


class TestNoTargetMutation:
    def test_plan_unchanged_after_execution(self):
        _, plan = _build(_intent(), ("identify alice", "confirm employment"))
        adapter = _InMemoryAdapter({
            plan.steps[0].step_id: [_make_candidate(plan.steps[0], "s", "c")],
            plan.steps[1].step_id: [_make_candidate(plan.steps[1], "s", "c2")],
        })
        execute_retrieval_plan(plan, adapter)
        assert plan.state == PlanState.PENDING
        assert len(plan.steps) == 2


class TestAdapterContract:
    def test_adapter_protocol_is_runtime_checkable(self):
        adapter = _InMemoryAdapter({})
        assert isinstance(adapter, RetrievalAdapter)

    def test_none_plan_raises(self):
        with pytest.raises(ValueError, match="None plan"):
            execute_retrieval_plan(None, _InMemoryAdapter({}))  # type: ignore[arg-type]

    def test_none_adapter_raises(self):
        _, plan = _build(_intent(), ("identify alice",))
        with pytest.raises(ValueError, match="adapter"):
            execute_retrieval_plan(plan, None)  # type: ignore[arg-type]

    def test_failing_adapter_records_failure(self):
        _, plan = _build(_intent(), ("identify alice",))
        adapter = _FailingAdapter()
        run = execute_retrieval_plan(plan, adapter)
        assert run.state == RunState.PARTIAL
        assert run.failed_count == 1
        assert run.step_results[0].state == StepResultState.FAILED
        assert run.step_results[0].error_message


class TestCandidateMetadataIsolation:
    def test_record_conversion_detaches_nested_metadata(self) -> None:
        _, plan = _build(_intent(), ("identify alice",))
        candidate = _make_candidate(plan.steps[0], "source", "Alice")
        candidate.metadata["nested"] = {"tags": ["candidate"]}

        record = _candidate_to_record(candidate)
        record["metadata"]["nested"]["tags"].append("record")
        assert candidate.metadata["nested"]["tags"] == ["candidate"]

        rebuilt = _candidate_from_record(record)
        record["metadata"]["nested"]["tags"].append("caller")
        assert rebuilt.metadata["nested"]["tags"] == ["candidate", "record"]
