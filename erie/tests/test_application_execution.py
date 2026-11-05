"""Focused regression for the application execution facade (OCME 004)
and its result surface (OCME 005).

Proves ERIE's composed entry points (``erie.application.execute_question``
and ``execute_target``) over a stub adapter — no store, no network:

A. sufficient evidence      -> supported execution with provenance identity
B. insufficient evidence    -> cannot-answer with the gap preserved
C. provider failure         -> cannot-answer, failure distinguishable from B

Plus the facade's own contract: it *is* the existing stage sequence (same
identities as composing the stages by hand), it is deterministic, it closes
the docket/trace path without fabricating evidence, and it adds no validation
of its own.

And the result surface: the evidence behind a result is readable directly from
``QuestionExecution`` — exactly the candidates the run retrieved and the ones
ERIE's readiness gate attributed to the answer — while a refusal reports no
support at all, even when a criterion was individually satisfied.

And multi-criterion execution (OCME 006): ``execute_target`` runs an
already-defined target — several criteria, distinct evidence per criterion —
through the same composition path; ``criterion_support`` reports each
criterion's own outcome, so partial support stays visible and attributable
while the overall answer is blocked.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import pytest

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.application import (
    CriterionSupport,
    ExecutionTarget,
    QuestionExecution,
    execute_question,
    execute_target,
)
from erie.docket import evidence_id_from_reference
from erie.target import (
    ActiveTarget,
    TargetCompositionError,
    create_intent,
    create_target,
)
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalAdapter,
    RetrievalError,
    RetrievalStep,
    bind_evidence_to_criteria,
    build_answer_readiness_packet,
    build_retrieval_understanding_report,
    build_retrieval_understanding_seed,
    build_supported_answer_draft,
    canonical_candidate_id,
    evaluate_evidence_sufficiency,
    execute_retrieval_plan,
    export_answer_trace,
    plan_retrieval,
    render_supported_answer,
)

QUESTION = "Who signed the contract?"
REFERENCE = EvidenceReference(
    source_id="acme-interview",
    location="transcript/42",
    acquired_at=datetime(2026, 1, 1, 12, 0, 0),
)
EVIDENCE_ID = evidence_id_from_reference(REFERENCE)
EXCERPT = "Acme signed the contract on June 4."


def _candidate(
    step: RetrievalStep,
    *,
    evidence_kind: str | None = None,
    reference: EvidenceReference = REFERENCE,
    excerpt: str = EXCERPT,
) -> EvidenceCandidate:
    """The candidate a store-backed adapter would return for this step."""
    content_reference = evidence_id_from_reference(reference)
    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(
            step.step_id, reference.source_id, content_reference
        ),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=reference.source_id,
        content_reference=content_reference,
        excerpt=excerpt,
        evidence_kind=evidence_kind or step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="test_adapter",
        metadata={
            "evidence": Evidence(content=excerpt, reference=reference),
            "asserts": f"{excerpt} (fixture assertion)",
        },
    )


class _StubAdapter:
    """Adapter stub: candidates on demand, or a provider failure.

    ``evidence_kind`` overrides the kind of the returned candidate, which is
    how a run can retrieve something bound to the criterion yet insufficient:
    sufficiency never counts a candidate whose kind is not the expected one.
    """

    def __init__(
        self,
        *,
        found: bool = True,
        failure: str | None = None,
        evidence_kind: str | None = None,
    ) -> None:
        self._found = found
        self._failure = failure
        self._evidence_kind = evidence_kind

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if self._failure is not None:
            raise RetrievalError(self._failure)
        if not self._found:
            return []
        return [_candidate(step, evidence_kind=self._evidence_kind)]


class _DuplicateCandidateAdapter:
    """Adapter fixture that returns the same candidate identity twice."""

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        candidate = _candidate(step)
        return [candidate, candidate]


class _InvalidCandidateAdapter:
    """Adapter fixture that supplies an ID unrelated to its references."""

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        candidate = _candidate(step)
        return [replace(candidate, candidate_id="rcand_forged")]


class _MalformedCandidateAdapter:
    """Adapter fixture that supplies a candidate with an invalid excerpt type."""

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        candidate = _candidate(step)
        return [replace(candidate, excerpt=42)]  # type: ignore[arg-type]


class _PartialAdapter:
    """Adapter stub that answers only the steps whose description names it."""

    def __init__(self, *, answering: str | tuple[str, ...]) -> None:
        self._answering = (answering,) if isinstance(answering, str) else answering

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        for answer in self._answering:
            if answer in step.evidence_description.lower():
                return [
                    _candidate(
                        step,
                        reference=EvidenceReference(
                            source_id=f"src-{answer}",
                            location="loc/1",
                            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
                        ),
                        excerpt=f"{answer} evidence",
                    )
                ]
        return []


def _multi_target(question: str, descriptions: tuple[str, ...]) -> ActiveTarget:
    """A target with several criteria, built through ERIE's public target API."""
    return create_target(create_intent(question), descriptions)


def _execute_multi(
    descriptions: tuple[str, ...],
    adapter: RetrievalAdapter,
    *,
    question: str = QUESTION,
) -> QuestionExecution:
    """Execute a multi-criterion target through the public facade.

    The multi-criterion path ERIE's application layer now owns directly:
    ``execute_target`` runs the supplied target through the same composition
    ``execute_question`` uses — no stage reproduced at the call site.
    """
    return execute_target(_multi_target(question, descriptions), adapter)


# --- A: sufficient evidence -------------------------------------------------


def test_sufficient_evidence_yields_supported_execution() -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    assert isinstance(execution, QuestionExecution)
    assert execution.question == QUESTION
    assert execution.state.value == "answered"
    assert execution.readiness_state.value == "ready"
    assert execution.evidence_ids == (EVIDENCE_ID,)
    assert execution.source_references == ("acme-interview",)
    assert execution.unresolved_gaps == ()
    assert execution.retrieval_failures == ()
    assert execution.target_id.startswith("target_")
    assert execution.answer_id.startswith("rans_")
    assert execution.trace_id.startswith("atexp_")
    assert execution.docket_id.startswith("docket_")
    # ERIE's deterministic fragment text is metadata-derived, never raw
    # candidate content (SupportedAnswerFragment) — retrieved content stays on
    # the run's candidates, which the facade hands back untouched.
    assert execution.text
    assert execution.run.step_results[0].candidates[0].excerpt == EXCERPT


# --- B: insufficient evidence ----------------------------------------------


def test_insufficient_evidence_preserves_the_gap() -> None:
    execution = execute_question(QUESTION, _StubAdapter(found=False))

    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    assert execution.evidence_ids == ()
    assert execution.source_references == ()
    assert execution.unresolved_gaps, "the gap must be preserved, not dropped"
    assert all(gap.startswith("criterion_") for gap in execution.unresolved_gaps)
    # The source simply knows nothing — that is not provider trouble.
    assert execution.retrieval_failures == ()


# --- C: provider failure ----------------------------------------------------


def test_provider_failure_is_distinguishable_from_no_evidence() -> None:
    execution = execute_question(
        QUESTION, _StubAdapter(failure="wikipedia: connection refused")
    )

    # No candidates -> cannot-answer, never manufactured support.
    assert execution.state.value == "cannot_answer"
    assert execution.evidence_ids == ()
    assert execution.unresolved_gaps
    assert execution.run.state.value == "partial"
    # ...and the failure is visible, distinct from outcome B.
    assert execution.retrieval_failures == ("wikipedia: connection refused",)


# --- facade contract --------------------------------------------------------


def test_execution_matches_composing_the_stages_by_hand() -> None:
    """The facade is the existing sequence — same identities, same artifacts."""
    adapter = _StubAdapter()

    target = create_target(create_intent(QUESTION), (QUESTION,))
    plan = plan_retrieval(target)
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    packet = build_answer_readiness_packet(seed)
    drafted = render_supported_answer(build_supported_answer_draft(packet))
    trace = export_answer_trace(drafted)

    execution = execute_question(QUESTION, _StubAdapter())

    assert execution.target_id == target.target_id
    assert execution.answer_id == drafted.answer_id
    assert execution.trace.export_id == trace.export_id
    assert execution.text == drafted.text
    assert execution.source_references == drafted.source_refs
    assert execution.evidence_ids == (EVIDENCE_ID,)
    assert execution.readiness.packet_id == packet.packet_id


def test_execution_is_deterministic() -> None:
    first = execute_question(QUESTION, _StubAdapter())
    second = execute_question(QUESTION, _StubAdapter())

    assert first.target_id == second.target_id
    assert first.answer_id == second.answer_id
    assert first.trace_id == second.trace_id
    assert first.docket_id == second.docket_id
    assert first.evidence_ids == second.evidence_ids
    assert first.unresolved_gaps == second.unresolved_gaps


def test_docket_closes_provenance_without_fabricating_evidence() -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    assert execution.docket.target == QUESTION.lower()
    assert execution.docket.member_evidence_ids == (EVIDENCE_ID,)
    assert execution.docket.source_ids == ("acme-interview",)
    assert execution.docket.retrieval_context_id == execution.run.run_id
    assert execution.docket.derived_output_ids == (execution.answer_id,)
    assert execution.docket.unresolved == tuple(
        sorted(execution.understanding.unresolved_gaps)
    )
    # The answer carries the Docket reference, and no invented evidence.
    assert execution.docketed.docket_id == execution.docket_id
    assert execution.docketed.answer.output == execution.text
    assert execution.docketed.answer.evidence == EvidenceSet()


def test_no_support_still_closes_a_docket() -> None:
    execution = execute_question(QUESTION, _StubAdapter(found=False))

    assert execution.docket.member_evidence_ids == ()
    assert execution.docket.unresolved == tuple(sorted(execution.unresolved_gaps))
    assert execution.docketed.docket_id == execution.docket_id


def test_empty_question_is_rejected_by_erie_itself() -> None:
    with pytest.raises(TargetCompositionError):
        execute_question("   ", _StubAdapter())


# --- result surface: the evidence behind the result (OCME 005) -------------


def test_supported_result_exposes_its_supporting_evidence() -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    (evidence,) = execution.supporting_evidence
    # The exposed item *is* the candidate the run retrieved — not a copy and
    # not a re-derivation — so it carries identity, source, content, and the
    # provider's provenance.
    assert evidence == execution.run.step_results[0].candidates[0]
    assert evidence.content_reference == EVIDENCE_ID
    assert evidence.source_reference == "acme-interview"
    assert evidence.excerpt == EXCERPT
    assert evidence.provenance == "test_adapter"


def test_exposed_evidence_is_the_canonical_retrieved_candidates() -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    canonical = tuple(
        candidate
        for step_result in execution.run.step_results
        for candidate in step_result.candidates
    )
    assert execution.retrieved_evidence == canonical

    # Support is the very set ERIE's readiness gate attributed to the answer,
    # reported as a run-ordered subset of what was retrieved.
    attributed = {
        candidate_id
        for ingredient in execution.readiness.answer_ingredients
        for candidate_id in ingredient.evidence_candidate_ids
    }
    assert [c.candidate_id for c in execution.supporting_evidence] == [
        c.candidate_id for c in canonical if c.candidate_id in attributed
    ]
    # ...whose sources are the sources the rendered answer cites, and whose
    # evidence records are among the ones the Docket compiled.
    assert {c.source_reference for c in execution.supporting_evidence} == set(
        execution.source_references
    )
    assert {c.content_reference for c in execution.supporting_evidence} <= set(
        execution.evidence_ids
    )


def test_insufficient_result_exposes_no_fabricated_evidence() -> None:
    execution = execute_question(QUESTION, _StubAdapter(found=False))

    assert execution.state.value == "cannot_answer"
    assert execution.supporting_evidence == ()
    assert execution.retrieved_evidence == ()
    assert execution.unresolved_gaps
    # The source knew nothing — that is not provider trouble.
    assert execution.retrieval_failures == ()


def test_retrieved_but_unsupportive_evidence_never_becomes_support() -> None:
    execution = execute_question(QUESTION, _StubAdapter(evidence_kind="opinion"))

    # ERIE retrieved something and bound it to the criterion, but it is not the
    # evidence that criterion needs: still a refusal, still no support — while
    # what was retrieved stays readable, and the Docket compiles it alongside
    # the gap rather than dropping it.
    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    assert len(execution.retrieved_evidence) == 1
    assert execution.supporting_evidence == ()
    assert execution.evidence_ids == (EVIDENCE_ID,)
    assert execution.unresolved_gaps


def test_provider_failure_exposes_no_fabricated_evidence() -> None:
    execution = execute_question(QUESTION, _StubAdapter(failure="provider down"))

    assert execution.state.value == "cannot_answer"
    assert execution.supporting_evidence == ()
    assert execution.retrieved_evidence == ()
    assert execution.retrieval_failures == ("provider down",)


def test_a_refusal_never_reports_support_even_when_a_criterion_was_supported() -> None:
    """The result surface's contract — not an artefact of single-criterion runs.

    ``execute_question`` derives exactly one criterion, but ERIE's stages support
    more than that.  This composes them by hand so the partial case is real: one
    criterion is genuinely supported (the readiness gate lists an ingredient
    carrying evidence), another is not, and ERIE therefore refuses.
    """
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _PartialAdapter(answering="contract"),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    # ERIE really did find support for one criterion...
    assert any(
        ingredient.evidence_candidate_ids
        for ingredient in execution.readiness.answer_ingredients
    )
    # ...but a refusal reports none of it as support for an answer; the partial
    # picture stays visible unflattened as retrieval, not as support.
    assert execution.supporting_evidence == ()
    assert execution.retrieved_evidence
    assert execution.unresolved_gaps


def test_result_identities_are_readable_without_stage_traversal() -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    assert execution.target_id == execution.understanding.target_id
    assert execution.answer_id == execution.answer.answer_id
    assert execution.trace_id == execution.trace.export_id
    assert execution.docket_id == execution.docket.docket_id
    assert execution.evidence_ids == execution.docket.member_evidence_ids
    assert execution.source_references == execution.answer.source_refs
    assert execution.unresolved_gaps == execution.understanding.unresolved_gaps


def test_result_surface_is_deterministic() -> None:
    def signature(execution: QuestionExecution) -> tuple[object, ...]:
        return (
            execution.state,
            execution.target_id,
            execution.answer_id,
            execution.trace_id,
            execution.docket_id,
            tuple(
                (
                    candidate.candidate_id,
                    candidate.content_reference,
                    candidate.source_reference,
                    candidate.excerpt,
                    candidate.provenance,
                )
                for candidate in execution.supporting_evidence
            ),
            tuple(
                candidate.candidate_id for candidate in execution.retrieved_evidence
            ),
        )

    assert signature(execute_question(QUESTION, _StubAdapter())) == signature(
        execute_question(QUESTION, _StubAdapter())
    )


# --- multi-criterion execution: execute_target (OCME 006) -------------------


def test_supplied_target_identity_is_preserved() -> None:
    target = _multi_target(QUESTION, (QUESTION, "Who authored the memo?"))

    execution = execute_target(target, _StubAdapter())

    # The supplied target *is* the target executed — the run, the plan, the
    # packet, and the docket all carry its identity, and criterion ids come
    # from it, not from any re-derivation.
    assert execution.target_id == target.target_id
    assert execution.readiness.target_id == target.target_id
    # The candidates the run retrieved carry the supplied target's identity.
    assert all(
        candidate.target_id == target.target_id
        for candidate in execution.retrieved_evidence
    )
    assert {c.criterion_id for c in target.criteria} == {
        support.criterion_id for support in execution.criterion_support
    }


def test_all_supported_multi_criterion_execution_is_ready() -> None:
    execution = _execute_multi(
        ("Who signed the contract?", "Who initialed the memo?"),
        _StubAdapter(),
    )

    assert execution.state.value == "answered"
    assert execution.readiness_state.value == "ready"
    assert execution.unresolved_gaps == ()
    assert len(execution.criterion_support) == 2
    assert all(
        support.state.value == "sufficient"
        and support.supporting_evidence
        for support in execution.criterion_support
    )


def test_partial_support_stays_visible_while_the_answer_is_blocked() -> None:
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _PartialAdapter(answering="contract"),
    )

    supported, unresolved = execution.criterion_support
    # Both truths at once: A really was supported...
    assert supported.state.value == "sufficient"
    assert supported.supporting_evidence
    assert supported.unresolved_reason == ""
    # ...B really was not...
    assert unresolved.state.value == "insufficient"
    assert unresolved.supporting_evidence == ()
    assert unresolved.unresolved_reason
    # ...and the overall answer was therefore blocked.
    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    assert execution.supported_criteria == (supported.criterion_id,)
    assert execution.unresolved_criteria == (unresolved.criterion_id,)
    assert execution.unresolved_gaps == (unresolved.criterion_id,)


def test_evidence_attribution_remains_criterion_specific() -> None:
    execution = _execute_multi(
        ("Who signed the contract?", "Who initialed the memo?"),
        _StubAdapter(),
    )

    supports = {s.description: s for s in execution.criterion_support}
    contract, memo = supports[QUESTION], supports["Who initialed the memo?"]
    assert contract.supporting_evidence == (contract.supporting_evidence[0],)
    assert memo.supporting_evidence == (memo.supporting_evidence[0],)
    # Distinct criteria, distinct evidence — each derived from ERIE's own
    # per-criterion attribution, not from candidate co-occurrence.
    assert (
        contract.supporting_evidence[0].candidate_id
        != memo.supporting_evidence[0].candidate_id
    )
    # Each criterion's evidence is exactly what ERIE's readiness gate
    # attributed to that criterion's answer ingredient.
    ingredients = {
        ingredient.criterion_id: ingredient
        for ingredient in execution.readiness.answer_ingredients
    }
    for support in execution.criterion_support:
        assert {c.candidate_id for c in support.supporting_evidence} == set(
            ingredients[support.criterion_id].evidence_candidate_ids
        )


def test_unsupported_criteria_never_inherit_another_criterions_evidence() -> None:
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _PartialAdapter(answering="contract"),
    )

    supported, unresolved = execution.criterion_support
    assert supported.supporting_evidence
    assert unresolved.supporting_evidence == ()
    # And the run's candidates for the unresolved criterion bind only to it —
    # the empty step contributed nothing that could be misattributed.
    assert unresolved.criterion_id in execution.unresolved_gaps
    assert supported.criterion_id not in execution.unresolved_gaps


def test_no_support_stays_blocked_with_gaps_preserved() -> None:
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _StubAdapter(found=False),
    )

    assert execution.state.value == "cannot_answer"
    assert execution.readiness_state.value == "blocked_insufficient_evidence"
    assert execution.supported_criteria == ()
    assert execution.unresolved_criteria == (
        execution.unresolved_gaps
    ) or set(execution.unresolved_criteria) == set(execution.unresolved_gaps)
    assert all(support.state.value == "insufficient" for support in execution.criterion_support)
    assert all(
        support.supporting_evidence == () for support in execution.criterion_support
    )
    assert len(execution.unresolved_gaps) == 2


def test_provider_failure_remains_distinct_from_insufficient_evidence() -> None:
    failed = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _StubAdapter(failure="provider down"),
    )
    empty = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _StubAdapter(found=False),
    )

    for execution in (failed, empty):
        assert execution.state.value == "cannot_answer"
        assert execution.readiness_state.value == "blocked_insufficient_evidence"
        assert execution.retrieved_evidence == ()
    # The provider failure is visible as failure — once per planned step —
    # while the empty source is not a failure at all.
    assert failed.retrieval_failures == ("provider down", "provider down")
    assert failed.run.state.value == "partial"
    assert empty.retrieval_failures == ()
    assert empty.run.state.value != "partial"


def test_trace_and_docket_preserve_multi_criterion_state() -> None:
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _PartialAdapter(answering="contract"),
    )

    supported, unresolved = execution.criterion_support
    # The trace carries the answer ERIE rendered for the multi-criterion
    # target; the docket compiles the retrieved evidence alongside the gap.
    assert execution.trace.answer_id == execution.answer_id
    assert execution.docket.target == QUESTION.lower()
    assert execution.docket.member_evidence_ids == (
        supported.supporting_evidence[0].content_reference,
    )
    assert execution.docket.unresolved == (unresolved.criterion_id,)
    assert execution.docket.derived_output_ids == (execution.answer_id,)
    assert execution.docketed.docket_id == execution.docket_id


def test_multi_criterion_execution_is_deterministic() -> None:
    first = _execute_multi(
        (QUESTION, "Who authored the memo?"), _PartialAdapter(answering="contract")
    )
    second = _execute_multi(
        (QUESTION, "Who authored the memo?"), _PartialAdapter(answering="contract")
    )

    assert first.target_id == second.target_id
    assert first.answer_id == second.answer_id
    assert first.trace_id == second.trace_id
    assert first.docket_id == second.docket_id
    assert first.criterion_support == second.criterion_support


def test_execute_question_behavior_and_identities_are_unchanged() -> None:
    """The OCME 001–005 path keeps its exact identities and surface."""
    execution = execute_question(QUESTION, _StubAdapter())
    hand = _execute_multi((QUESTION,), _StubAdapter(), question=QUESTION)

    # Same target (identical intent + criterion description), same artifacts.
    assert hand.target_id == execution.target_id
    assert hand.answer_id == execution.answer_id
    assert hand.trace_id == execution.trace_id
    assert hand.docket_id == execution.docket_id
    assert hand.supporting_evidence == execution.supporting_evidence
    # And the question path still reads as a question.
    assert execution.question == QUESTION
    assert execution.criterion_support[0].description == QUESTION


def test_both_entry_points_share_one_composition_path() -> None:
    """``execute_question`` IS ``execute_target`` of the derived target."""
    derived = create_target(create_intent(QUESTION), (QUESTION,))

    from_question = execute_question(QUESTION, _StubAdapter())
    from_target = execute_target(derived, _StubAdapter())

    assert from_question.target_id == from_target.target_id
    assert from_question.docket_id == from_target.docket_id
    assert from_question.docket.target == from_target.docket.target
    assert from_question.answer_id == from_target.answer_id
    assert from_question.trace_id == from_target.trace_id


def test_execution_target_rejects_ambiguous_or_empty_requests() -> None:
    target = _multi_target(QUESTION, (QUESTION,))

    with pytest.raises(ValueError):
        ExecutionTarget(question=QUESTION, target=target).resolve()
    with pytest.raises(ValueError):
        ExecutionTarget().resolve()


def test_criterion_support_projection_is_derived_from_canonical_artifacts() -> None:
    execution = _execute_multi(
        (QUESTION, "Who authored the memo?"),
        _PartialAdapter(answering="contract"),
    )

    summaries = {
        summary.criterion_id: summary
        for summary in execution.understanding.criterion_summaries
    }
    candidates = {
        candidate.candidate_id: candidate
        for candidate in execution.retrieved_evidence
    }
    for support in execution.criterion_support:
        summary = summaries[support.criterion_id]
        assert support.state is summary.sufficiency_state
        assert support.missing_evidence == summary.missing_evidence
        assert support.unresolved_reason == summary.unresolved_reason
        assert support.supporting_evidence == tuple(
            candidates[cid] for cid in summary.supporting_candidate_ids
        )
    # And it is a plain projection: frozen dataclass, constructible from the
    # artifacts — not a second sufficiency or readiness model.
    assert isinstance(execution.criterion_support[0], CriterionSupport)


def test_duplicate_candidate_ids_are_kept_without_gaining_confidence() -> None:
    """Duplicate candidate ids are kept literally; decisions don't change."""
    execution = execute_question(QUESTION, _DuplicateCandidateAdapter())

    step_result = execution.run.step_results[0]
    assert step_result.state.value == "complete"
    assert len(step_result.candidates) == 2
    assert (
        step_result.candidates[0].candidate_id
        == step_result.candidates[1].candidate_id
    )
    # Docket composition canonicalizes to a sorted-unique set.
    assert len(execution.docket.member_evidence_ids) == 1


def test_candidate_id_must_match_step_source_and_content() -> None:
    execution = execute_question(QUESTION, _InvalidCandidateAdapter())

    step_result = execution.run.step_results[0]
    assert step_result.state.value == "failed"
    assert (
        "does not match its step, source, and content references"
        in step_result.error_message
    )
    assert execution.supporting_evidence == ()


def test_malformed_candidate_fields_fail_retrieval_step() -> None:
    execution = execute_question(QUESTION, _MalformedCandidateAdapter())

    step_result = execution.run.step_results[0]
    assert step_result.state.value == "failed"
    assert "candidate excerpt must be a string" in step_result.error_message
    assert execution.supporting_evidence == ()
