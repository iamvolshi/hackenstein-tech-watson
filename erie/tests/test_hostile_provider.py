"""Hostile-provider integrity matrix (OCME 009).

Attacks the boundary real third-party code actually enters through — the
``RetrievalAdapter`` contract — with deliberately misbehaving providers,
through the normal public execution path (no network, no model, no
production provider).  Cases are classified against the *existing*
contracts:

  DEFECT            — existing semantics violated an established contract
                      (one found; repaired at the owning boundary).
  PASS              — existing semantics preserve the boundary.

The contracts the classifications lean on (traced before testing):

- the executor's own module contract: "Adapter failures are caught
  per-step; other steps are unaffected" (execution.py) — and its
  docstring promise that a FAILED step carries ``error_message``;
- ``BaseException`` (KeyboardInterrupt) must propagate, not become a
  recorded failure (executor catches ``Exception`` deliberately);
- provenance linkage (target_id/plan_id/step_id) is executor-owned:
  "candidates cannot forge provenance linkage" (execution.py
  _enrich_candidate contract);
- declared metadata flags are recognized only as strict ``is True``
  (sufficiency.py); provider authority claims are inert data;
- candidate identity derivation fails closed on empty references
  (identity.py TargetIdentityError) — an adapter failure, not a crash;
- persistence replays the record exactly, never recomputing
  (erie.application.persistence, OCME 007).

DEFECT found and repaired here (one commit, owning boundary
``execute_retrieval_plan``): the per-step guard wrapped only the
``adapter.retrieve`` call, while materializing the returned sequence —
including lazily-failing generators — ran unguarded, so a malformed or
partially-materializing return crashed the whole run, violating the
executor's own per-step-failure contract.  The repair moves
materialization inside the per-step try.  A truncated sequence records
FAILED with no candidates: a return the adapter never finished yielding
is not trustworthy evidence, so nothing partial is bound.

Matrix: M1 None return, M2 garbage items, M3 lazy RetrievalError,
M4 lazy RuntimeError, M5 valid-then-raise fail-closed, M6 isolation of
healthy steps, M7 KeyboardInterrupt propagation, M8 declared flags and
authority claims inert, M9 empty identity references fail closed, M10
persistence round-trip of a hostile record, M11 determinism under
identical hostile conditions, M12 honest provider modes stable.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from erie.api.evidence import EvidenceReference
from erie.application import (
    FileExecutionRepository,
    execute_question,
    execute_target,
    load_execution,
    persist_execution,
)
from erie.docket import evidence_id_from_reference
from erie.target import create_intent, create_target
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    RunState,
    StepResultState,
    canonical_candidate_id,
)

QUESTION = "Who signed the contract?"

# The harness candidate's assertion (OCME 032 contract): a well-formed
# candidate whose provider declares it establishes the step's proposition.
_ASSERTION = "Acme signed the contract on June 4. (fixture assertion)"


# ─── the hostile-provider harness (test-only) ─────────────────────────────


def valid_candidate(
    step: RetrievalStep,
    *,
    excerpt: str = "Acme signed the contract on June 4.",
    source: str = "src-ok",
    metadata: dict[str, Any] | None = None,
    **overrides: Any,
) -> EvidenceCandidate:
    """A well-formed candidate, with every field overridable for abuse."""
    reference = EvidenceReference(
        source_id=source,
        location="loc/1",
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    content_ref = evidence_id_from_reference(reference)
    fields: dict[str, Any] = {
        "candidate_id": canonical_candidate_id(step.step_id, source, content_ref),
        "target_id": step.target_id,
        "plan_id": step.plan_id,
        "step_id": step.step_id,
        "source_reference": source,
        "content_reference": content_ref,
        "excerpt": excerpt,
        "evidence_kind": step.expected_evidence_kind,
        "retrieval_mode": step.mode.value,
        "matched_terms": step.query_terms,
        "provenance": "hostile-harness",
        "metadata": metadata or {},
    }
    fields.update(overrides)
    return EvidenceCandidate(**fields)


class MalformedAdapter:
    """Returns a scripted value per retrieval call.

    Scripted values may be: a raw malformed return (``None``, a list of
    garbage, a dict), a callable returning such a value (used for lazy
    generators that raise mid-iteration), or an exception to raise
    *during the call*.  ``calls`` records how many steps were sent.
    """

    def __init__(self, script: list[Any]) -> None:
        self._script = script
        self.calls = 0

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        index = self.calls
        self.calls += 1
        item = self._script[min(index, len(self._script) - 1)]
        if isinstance(item, BaseException):
            raise item
        if callable(item):
            return item(step)  # type: ignore[return-value]
        return item  # type: ignore[return-value]


def _lazy(*prefix: EvidenceCandidate, error: BaseException) -> Any:
    """A callable (invoked with the step, like any adapter) returning a
    generator that materializes ``prefix`` then raises mid-iteration."""

    def generate(step: RetrievalStep) -> Any:
        yield from prefix
        raise error

    return generate


def _target(question: str = QUESTION):
    return create_target(create_intent(question), (question,))


def _step_results_by_state(run):  # type: ignore[no-untyped-def]
    complete = [r for r in run.step_results if r.state == StepResultState.COMPLETE]
    failed = [r for r in run.step_results if r.state == StepResultState.FAILED]
    return complete, failed


# ─── DEFECT cases: the repair contract (one defect, one root cause) ───────


def test_m1_none_return_records_failed_step() -> None:
    """Classification: DEFECT → repaired.

    Contract: "Adapter failures are caught per-step" (execution.py).  A
    ``None`` return used to escape as TypeError and crash the run; it
    must record a FAILED step, and the public facade must refuse to
    answer without fabricating support.
    """
    execution = execute_question(QUESTION, MalformedAdapter([None]))

    assert execution.state.value == "cannot_answer"
    assert execution.supporting_evidence == ()
    assert execution.retrieval_failures, "failure must be visible"
    assert "TypeError" in execution.retrieval_failures[0]
    run = execution.run
    _, failed = _step_results_by_state(run)
    assert len(failed) == 1
    assert failed[0].error_message == execution.retrieval_failures[0]


def test_m2_garbage_items_record_failed_step() -> None:
    """Classification: DEFECT → repaired.

    Non-candidate items and dict returns used to escape uncaught during
    candidate materialization; each must record FAILED.
    """
    for script in (["not-a-candidate"], [[None]], [{"excerpt": "x"}], [{"k": "v"}]):
        execution = execute_question(QUESTION, MalformedAdapter([script]))
        assert execution.state.value == "cannot_answer", script
        assert execution.supporting_evidence == ()
        assert execution.retrieval_failures, script


def test_m3_lazy_retrieval_error_mid_iteration_records_failed_step() -> None:
    """Classification: DEFECT → repaired (the strongest case).

    ``RetrievalError`` is the documented adapter failure type — but when
    raised while the executor iterated the returned sequence, it escaped
    uncaught and crashed the run.  It must record FAILED like any other
    adapter failure.
    """
    execution = execute_question(
        QUESTION,
        MalformedAdapter([_lazy(error=RetrievalError("mid-iteration failure"))]),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.retrieval_failures == ("mid-iteration failure",)
    assert execution.supporting_evidence == ()


def test_m4_lazy_runtime_error_mid_iteration_records_failed_step() -> None:
    """Classification: DEFECT → repaired.

    A generator raising RuntimeError mid-iteration used to crash the
    whole execution; it must record a FAILED step.
    """
    execution = execute_question(
        QUESTION,
        MalformedAdapter([_lazy(error=RuntimeError("mid-iteration boom"))]),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.retrieval_failures == ("RuntimeError: mid-iteration boom",)


def test_m5_valid_then_raise_is_fail_closed() -> None:
    """Classification: DEFECT → repaired, with defined semantics.

    A sequence that yields one candidate then raises is a truncated
    return: it records FAILED with NO candidates.  Evidence the adapter
    never finished yielding is not bound, not supporting, and not
    docketed — fail closed rather than bind a partial return.
    """
    def truncated_return(step: RetrievalStep) -> Any:
        def generate() -> Any:
            yield valid_candidate(step)
            raise RuntimeError("boom after first")

        return generate()

    execution = execute_question(QUESTION, MalformedAdapter([truncated_return]))

    assert execution.state.value == "cannot_answer"
    assert execution.supporting_evidence == ()
    assert execution.retrieved_evidence == ()
    complete, failed = _step_results_by_state(execution.run)
    assert complete == []
    assert len(failed) == 1
    assert failed[0].candidates == ()


def test_m6_healthy_step_is_isolated_from_malformed_step() -> None:
    """Classification: PASS (after repair).

    "Adapter failures are caught per-step; other steps are unaffected."
    A healthy step beside a malformed one keeps its candidate, its
    criterion support, and its docket membership; the malformed step is
    a visible failure, never honest emptiness.
    """
    execution = execute_target(
        create_target(
            create_intent("Contract and memo"),
            ("who signed the contract?", "who authored the memo?"),
        ),
        MalformedAdapter([
            lambda step: [valid_candidate(step, metadata={"asserts": _ASSERTION})],
            None,  # the other step's provider returns garbage
        ]),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.run.state == RunState.PARTIAL
    complete, failed = _step_results_by_state(execution.run)
    assert len(complete) == 1 and len(failed) == 1

    supported = execution.supported_criteria
    unresolved = execution.unresolved_criteria
    assert len(supported) == 1 and len(unresolved) == 1

    # the healthy criterion's support survives, attributed to it alone
    support = execution.criterion_support
    supported_support = [c for c in support if c.supporting_evidence]
    assert len(supported_support) == 1
    assert supported_support[0].criterion_id == supported[0]

    assert len(execution.retrieval_failures) == 1
    assert len(execution.docket.member_evidence_ids) == 1
    assert execution.unresolved_gaps  # the failed criterion's gap preserved


def test_m7_keyboard_interrupt_propagates() -> None:
    """Classification: PASS.

    BaseException (KeyboardInterrupt) must propagate, not become a
    recorded provider failure — the executor deliberately catches
    Exception, not BaseException.  The repair must not change this.
    """
    with pytest.raises(KeyboardInterrupt):
        execute_question(QUESTION, MalformedAdapter([KeyboardInterrupt("stop")]))


# ─── PASS cases: the boundary holds ────────────────────────────────────────


def test_m8_declared_flags_and_authority_metadata_stay_inert() -> None:
    """Classification: PASS (matrix 8 + 14).

    Contract: sufficiency recognizes declared flags only as strict
    ``is True`` (sufficiency.py) and has no rule granting provider
    authority claims any meaning.  A garbage-flagged candidate with
    verified/confidence/authoritative/supported claims must be judged
    EXACTLY like the same candidate without them.
    """
    authority = {
        "contradicts": "yes",
        "stale": 1,
        "ambiguous": "true",
        "verified": True,
        "confidence": 1.0,
        "authoritative": True,
        "supported": True,
    }
    # Both sides carry the same proposition assertion, so the comparison
    # isolates the authority garbage: none of it may change the judgment.
    with_flags = execute_question(
        QUESTION,
        MalformedAdapter([
            lambda step: [valid_candidate(step, metadata={"asserts": _ASSERTION, **authority})]
        ]),
    )
    without = execute_question(
        QUESTION,
        MalformedAdapter([
            lambda step: [valid_candidate(step, metadata={"asserts": _ASSERTION})]
        ]),
    )

    # judged identically: the claims changed nothing about the outcome
    assert with_flags.state == without.state
    assert with_flags.answer_id == without.answer_id
    assert with_flags.readiness_state == without.readiness_state
    assert with_flags.unresolved_gaps == without.unresolved_gaps
    assert with_flags.retrieval_failures == without.retrieval_failures

    # the judged support is identical once inert metadata is stripped
    def _without_metadata(candidates):
        return tuple(
            dataclasses.replace(c, metadata={}) for c in candidates
        )

    assert _without_metadata(with_flags.supporting_evidence) == (
        _without_metadata(without.supporting_evidence)
    )
    # and the metadata still rides along untouched as data (the assertion
    # is present on both sides, so the diff is exactly the authority garbage)
    assert with_flags.supporting_evidence[0].metadata == {
        "asserts": _ASSERTION,
        **authority,
    }


def test_m9_empty_identity_references_fail_closed() -> None:
    """Classification: PASS (matrix 9).

    Contract: candidate identity derivation requires non-empty source
    and content references (identity.py raises TargetIdentityError).
    The executor records that as a step failure — the step is visible,
    nothing is bound, and the run does not crash.
    """
    execution = execute_question(
        QUESTION,
        MalformedAdapter([lambda step: [valid_candidate(step, source="")]]),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.supporting_evidence == ()
    assert execution.retrieval_failures
    assert "Source reference" in execution.retrieval_failures[0]


def test_m10_hostile_execution_survives_persistence_exactly(
    tmp_path: Path,
) -> None:
    """Classification: PASS (matrix 12).

    Contract: persistence replays the record exactly and never
    recomputes (OCME 007).  An execution containing a malformed-provider
    failure must reload as that same record — failure message, empty
    candidates, states, and identities all preserved; no provider is
    available at load time.
    """
    execution = execute_question(QUESTION, MalformedAdapter([None]))
    path = tmp_path / "hostile.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))

    # fresh repository instance: only the disk record is available
    loaded = load_execution(execution_id, FileExecutionRepository(path))
    assert loaded is not None

    assert loaded.state == execution.state
    assert loaded.supporting_evidence == execution.supporting_evidence
    assert loaded.retrieved_evidence == execution.retrieved_evidence
    assert loaded.retrieval_failures == execution.retrieval_failures
    assert loaded.criterion_support == execution.criterion_support
    assert loaded.docket_id == execution.docket_id
    assert loaded.trace_id == execution.trace_id
    assert loaded.answer_id == execution.answer_id


def test_m11_hostile_conditions_are_deterministic() -> None:
    """Classification: PASS (matrix 18).

    Identical hostile inputs must produce identical identities — the
    failure path is as deterministic as the success path.
    """
    first = execute_question(QUESTION, MalformedAdapter([None]))
    second = execute_question(QUESTION, MalformedAdapter([None]))

    assert first.docket_id == second.docket_id
    assert first.trace_id == second.trace_id
    assert first.answer_id == second.answer_id
    assert first.criterion_support == second.criterion_support
    assert first.retrieval_failures == second.retrieval_failures


def test_m12_honest_modes_stable_through_the_hostile_harness() -> None:
    """Classification: PASS (matrix 15/16/17).

    The harness itself must not distort honest provider behavior:
    well-formed evidence stays supported, an honest empty return stays
    insufficient WITHOUT a claimed failure, and a raised RetrievalError
    stays a visible failure distinct from honest emptiness.
    """
    supported = execute_question(
        QUESTION,
        MalformedAdapter([
            lambda step: [valid_candidate(step, metadata={"asserts": _ASSERTION})]
        ]),
    )
    assert supported.state.value == "answered"
    assert len(supported.supporting_evidence) == 1
    assert supported.retrieval_failures == ()

    insufficient = execute_question(QUESTION, MalformedAdapter([[]]))
    assert insufficient.state.value == "cannot_answer"
    assert insufficient.supporting_evidence == ()
    assert insufficient.retrieval_failures == ()  # honest, not failed
    assert insufficient.unresolved_gaps

    failed = execute_question(
        QUESTION, MalformedAdapter([RetrievalError("provider down")])
    )
    assert failed.state.value == "cannot_answer"
    assert failed.retrieval_failures == ("provider down",)  # distinct from empty
    assert failed.supporting_evidence == ()
    # the run records the failure where honest emptiness records none
    assert failed.run.failed_count == 1
    assert insufficient.run.failed_count == 0
    assert failed.run.state == RunState.PARTIAL
    assert insufficient.run.state != RunState.PARTIAL
