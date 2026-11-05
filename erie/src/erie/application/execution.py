"""Application execution — ERIE's composed entry points for questions and targets.

ERIE's stages are independently executable, and each is owned by the package
that defines its semantics:

  - ``erie.target`` owns the target: intent, criteria, and derived state.
  - ``erie.target.retrieval`` owns planning, execution, binding, sufficiency,
    understanding, readiness, drafting, rendering, and the answer trace.
  - ``erie.docket`` owns provenance closure.

An application that only wants to ask a question — or execute a target it
already holds — should not have to know that stage graph, nor reproduce its
order correctly at every call site.  This module is that composition and
nothing else: it sequences the existing stages in their established order,
threads their existing artifacts through unchanged, and closes the existing
docket/trace path.  ``execute_question`` and ``execute_target`` share one
internal composition path; neither duplicates the pipeline.

It adds no retrieval behavior, no sufficiency rule, no readiness or rendering
rule, no identity derivation, and no validation of its own — every decision
stays with the stage that owns it.  In particular, an empty question is
rejected by ``erie.target`` itself, not here.

This layer mints no evidence: it neither retrieves nor copies.  It does,
however, *index* the artifacts the stages produced, so that an ordinary
application can read the result — the evidence behind it, and each criterion's
own outcome — without walking retrieval steps and candidates to reassemble
what ERIE already knows.  The retrieved candidates stay the run's own objects,
and the compiled reference set stays on the docket.
"""

from __future__ import annotations

from dataclasses import dataclass

from erie.api.evidence import EvidenceSet
from erie.api.intelligence import InferenceResult
from erie.docket import (
    Docket,
    DocketedAnswer,
    attach_docket_to_answer,
    create_docket,
)
from erie.target import ActiveTarget, create_intent, create_target
from erie.target.retrieval import (
    AnswerBlocker,
    AnswerReadinessPacket,
    AnswerReadinessState,
    AnswerTraceExport,
    EvidenceCandidate,
    RenderedAnswer,
    RenderedAnswerState,
    RetrievalAdapter,
    RetrievalRun,
    StepResultState,
    SufficiencyState,
    UnderstandingReport,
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

__all__ = [
    "CriterionSupport",
    "ExecutionTarget",
    "QuestionExecution",
    "execute_question",
    "execute_target",
]


@dataclass(frozen=True)
class ExecutionTarget:
    """What one execution is for: either a question or an existing target.

    Exactly one must be given.  A question lets ``erie.target`` derive the
    intent, its single criterion, and every identity; an existing target is
    executed exactly as supplied — never reconstructed, re-derived, or
    collapsed, so its criterion identities are the ones every downstream
    artifact carries.
    """

    question: str = ""
    target: ActiveTarget | None = None

    @classmethod
    def from_question(cls, question: str) -> "ExecutionTarget":
        """An execution of the target ERIE derives from one question."""
        return cls(question=question)

    @classmethod
    def from_target(cls, target: ActiveTarget) -> "ExecutionTarget":
        """An execution of an already-defined target."""
        return cls(target=target)

    def resolve(self) -> tuple[ActiveTarget, str]:
        """The target to execute, and the label provenance records it under.

        Both paths converge on the same label rule — the target's intent
        description — because a question-derived target's intent *is* the
        question.  Executing a question and executing the equivalent
        pre-built target are therefore the same execution, identities
        included.
        """
        if self.target is not None:
            if self.question:
                raise ValueError("Give either a question or a target, not both.")
            return self.target, self.target.intent.description
        if self.question:
            target = create_target(create_intent(self.question), (self.question,))
            return target, self.question
        raise ValueError("An execution requires a question or a target.")


@dataclass(frozen=True)
class CriterionSupport:
    """One criterion's outcome, read from ERIE's canonical artifacts.

    ``supporting_evidence`` is the run's own candidates — the exact evidence
    ERIE's binding and sufficiency attributed to this criterion — never a
    copy, and never another criterion's evidence.  ``missing_evidence`` and
    ``unresolved_reason`` are ERIE's own explanations, empty when the
    criterion was supported.
    """

    criterion_id: str
    description: str
    state: SufficiencyState
    supporting_evidence: tuple[EvidenceCandidate, ...]
    missing_evidence: tuple[str, ...]
    unresolved_reason: str


@dataclass(frozen=True)
class QuestionExecution:
    """Everything one composed execution produced.

    Each field is the artifact of the stage that owns it, unmodified: nothing
    is copied, re-typed, or re-derived, so the identities, references, states,
    and reasons a consumer reads are exactly the ones ERIE's stages produced.

    The properties below are the application-facing reading of that result.
    Together they answer, without stage traversal, what ERIE concluded
    (``state``/``text``), which evidence stands behind it
    (``supporting_evidence``), what retrieval turned up at all
    (``retrieved_evidence``), where it came from (``source_references``,
    ``evidence_ids``), how each criterion fared (``criterion_support``,
    ``supported_criteria``, ``unresolved_criteria``, ``blockers``), what
    remained unresolved (``unresolved_gaps``), whether retrieval actually
    failed (``retrieval_failures``), and which execution this was
    (``target_id``, ``answer_id``, ``trace_id``, ``docket_id``).

    ``docketed`` attaches the Docket to an ``InferenceResult`` built from the
    rendered answer.  ERIE's application layer holds no evidence content —
    retrieval belongs to the adapter — so that attached evidence set is empty
    by construction rather than invented: the Docket is the reference
    compilation, and the retrieved excerpts are on ``run``'s candidates.
    """

    target_input: ExecutionTarget
    run: RetrievalRun
    understanding: UnderstandingReport
    readiness: AnswerReadinessPacket
    answer: RenderedAnswer
    trace: AnswerTraceExport
    docket: Docket
    docketed: DocketedAnswer

    @property
    def question(self) -> str:
        """The question executed — empty when an existing target was executed."""
        return self.target_input.question

    @property
    def target_id(self) -> str:
        """Identity of the target ERIE executed."""
        return self.understanding.target_id

    @property
    def answer_id(self) -> str:
        """Deterministic identity of the rendered answer."""
        return self.answer.answer_id

    @property
    def trace_id(self) -> str:
        """Deterministic identity of the exported answer trace."""
        return self.trace.export_id

    @property
    def docket_id(self) -> str:
        """Deterministic identity of the provenance compilation."""
        return self.docket.docket_id

    @property
    def state(self) -> RenderedAnswerState:
        """Whether ERIE answered or refused — never anything else."""
        return self.answer.state

    @property
    def readiness_state(self) -> AnswerReadinessState:
        """The readiness gate's state for this execution."""
        return self.readiness.readiness_state

    @property
    def text(self) -> str:
        """Rendered answer text: fragment text or a deterministic refusal."""
        return self.answer.text

    @property
    def source_references(self) -> tuple[str, ...]:
        """Source references attached to the rendered answer."""
        return self.answer.source_refs

    @property
    def evidence_ids(self) -> tuple[str, ...]:
        """The canonical, content-free evidence references in the Docket."""
        return self.docket.member_evidence_ids

    @property
    def retrieved_evidence(self) -> tuple[EvidenceCandidate, ...]:
        """Every candidate the retrieval run returned, in plan order.

        The raw retrieval result as the adapter supplied it — the executor has
        already stamped the authoritative target/plan/step ids — each carrying
        its candidate identity, source and content references, the provider's
        excerpt, and the provider's own provenance string.

        Failed and empty steps contribute nothing, so this is empty both when
        the source had nothing to offer and when retrieval never got as far as
        returning anything; ``retrieval_failures`` and the run's own state are
        what tell those apart.
        """
        return _candidates(self.run)

    @property
    def supporting_evidence(self) -> tuple[EvidenceCandidate, ...]:
        """The evidence behind the answer; empty whenever ERIE refused.

        These are the candidates ERIE's readiness gate attributed to the
        answer ingredients — exactly the evidence the rendered answer's
        fragments cite, so ``source_references`` re-derives their sources.

        A refusal carries none by construction: not answering means there is
        no answer for evidence to support.  A refusal may still rest on
        evidence ERIE did find (a supported criterion alongside an unresolved
        one); that partial picture stays visible, unflattened, in
        ``criterion_support`` and ``retrieved_evidence`` rather than being
        reported here as support for a conclusion ERIE declined to draw.

        Every member is also in ``retrieved_evidence``, in the same order.
        """
        if self.answer.state is not RenderedAnswerState.ANSWERED:
            return ()
        support_ids = {
            candidate_id
            for ingredient in self.readiness.answer_ingredients
            for candidate_id in ingredient.evidence_candidate_ids
        }
        return tuple(
            candidate
            for candidate in _candidates(self.run)
            if candidate.candidate_id in support_ids
        )

    @property
    def criterion_support(self) -> tuple[CriterionSupport, ...]:
        """Each criterion's own outcome — including under an overall refusal.

        Read from ``understanding``'s per-criterion summaries, which cover
        every criterion of the executed target, with each criterion's support
        resolved to the run's own candidates.  Partial support therefore stays
        visible and attributable: a criterion ERIE could support keeps its
        evidence even when another criterion blocks the final answer, and an
        unresolved criterion never inherits another criterion's evidence.
        """
        by_id = {
            candidate.candidate_id: candidate for candidate in _candidates(self.run)
        }
        return tuple(
            CriterionSupport(
                criterion_id=summary.criterion_id,
                description=summary.criterion_description,
                state=summary.sufficiency_state,
                supporting_evidence=tuple(
                    by_id[candidate_id]
                    for candidate_id in summary.supporting_candidate_ids
                    if candidate_id in by_id
                ),
                missing_evidence=summary.missing_evidence,
                unresolved_reason=summary.unresolved_reason,
            )
            for summary in self.understanding.criterion_summaries
        )

    @property
    def supported_criteria(self) -> tuple[str, ...]:
        """Criterion ids the readiness gate counted as satisfied."""
        return self.readiness.satisfied_criterion_ids

    @property
    def unresolved_criteria(self) -> tuple[str, ...]:
        """Criterion ids the readiness gate counted as unresolved."""
        return self.readiness.unresolved_criterion_ids

    @property
    def blockers(self) -> tuple[AnswerBlocker, ...]:
        """Why the readiness gate blocked — with the criteria each affects."""
        return self.readiness.blockers

    @property
    def unresolved_gaps(self) -> tuple[str, ...]:
        """Criterion ids ERIE could not support — preserved, never dropped."""
        return self.understanding.unresolved_gaps

    @property
    def retrieval_failures(self) -> tuple[str, ...]:
        """Messages of FAILED retrieval steps: provider trouble, not "no evidence"."""
        return tuple(
            step_result.error_message
            for step_result in self.run.step_results
            if step_result.state is StepResultState.FAILED
        )


def _candidates(run: RetrievalRun) -> tuple[EvidenceCandidate, ...]:
    """Every candidate the run retrieved, in plan order."""
    return tuple(
        candidate
        for step_result in run.step_results
        for candidate in step_result.candidates
    )


def _execute(
    request: ExecutionTarget, adapter: RetrievalAdapter
) -> QuestionExecution:
    """The one composition path both entry points converge on.

    The sequence is the one the stages already define, in their established
    order::

        target → plan → run → bindings → sufficiency → understanding → seed
        → readiness → draft → rendered answer → trace export → docket

    ``adapter`` is the existing provider boundary
    (``erie.target.retrieval.RetrievalAdapter``) — this function neither
    creates nor configures one.

    Retrieval failures stay the executor's to record: a raising adapter
    produces FAILED steps and a PARTIAL run, which contributes no candidates
    and therefore can never become support.  A Docket is always created —
    including the explicit no-support compilation when nothing was retrieved.
    """
    target, label = request.resolve()
    plan = plan_retrieval(target)
    run = execute_retrieval_plan(plan, adapter)
    bindings = bind_evidence_to_criteria(plan, run)
    sufficiency = evaluate_evidence_sufficiency(target, plan, run, bindings)
    understanding = build_retrieval_understanding_report(
        target, plan, run, bindings, sufficiency
    )
    seed = build_retrieval_understanding_seed(understanding)
    readiness_packet = build_answer_readiness_packet(seed)
    draft = build_supported_answer_draft(readiness_packet)
    answer = render_supported_answer(draft)
    trace = export_answer_trace(answer)

    # A Docket compiles references, never content: each retrieved candidate
    # contributes the provider's stable content reference and its source
    # reference.  ERIE reinterprets neither — the provider owns what its
    # references mean, and the Docket canonicalizes them exactly as it does
    # for any other composition.
    candidates = _candidates(run)
    docket = create_docket(
        label,
        (candidate.content_reference for candidate in candidates),
        source_ids=(candidate.source_reference for candidate in candidates),
        retrieval_context_id=run.run_id,
        unresolved=understanding.unresolved_gaps,
        derived_output_ids=(answer.answer_id,),
        allow_empty=True,
    )

    return QuestionExecution(
        target_input=request,
        run=run,
        understanding=understanding,
        readiness=readiness_packet,
        answer=answer,
        trace=trace,
        docket=docket,
        docketed=attach_docket_to_answer(
            InferenceResult(output=answer.text, evidence=EvidenceSet()),
            docket,
        ),
    )


def execute_question(question: str, adapter: RetrievalAdapter) -> QuestionExecution:
    """Execute ERIE's complete question path through an existing adapter.

    The question is the minimum input the path needs: ``erie.target`` derives
    the intent, the criterion, and every identity from it.  For executing a
    target that already exists, use :func:`execute_target` — both entry
    points share this one composition path.
    """
    return _execute(ExecutionTarget.from_question(question), adapter)


def execute_target(target: ActiveTarget, adapter: RetrievalAdapter) -> QuestionExecution:
    """Execute an already-defined target through the same composed path.

    The target is executed exactly as supplied: same identity, same criteria
    in their given order, every downstream identity originating from it.
    Multi-criterion targets are first-class — planning produces one step per
    unsatisfied criterion, and ``criterion_support`` reports each criterion's
    own outcome, so partial support stays visible and attributable even when
    the overall answer is blocked.
    """
    return _execute(ExecutionTarget.from_target(target), adapter)
