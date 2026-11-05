"""Application execution persistence — save a completed execution, load it back.

OCME's persistence boundary proves that a completed execution can cross a
process boundary without losing or changing the epistemic record already
established.  It is a coordinator, not a source of truth:

- **The record is the artifacts, not a summary.**  The persisted record holds
  exactly what :class:`~erie.application.execution.QuestionExecution` holds —
  the target input (question or supplied target), the retrieval run with its
  step states, candidates, excerpts, and provider metadata, the understanding
  report with per-criterion outcomes and gaps, the readiness packet, the
  rendered answer, the answer trace, and the docket.  ``docketed`` is the one
  derived member: it is the deterministic pairing of the persisted answer and
  docket and is rebuilt from them rather than stored twice.

- **Serialization belongs to the owners.**  Each artifact is converted by the
  record function its owning package defines (``erie.target``,
  ``erie.target.retrieval``, ``erie.docket`` — the established
  ``*_to_record`` / ``*_from_record`` convention).  This module composes
  those conversions and adds no domain semantics of its own.

- **Metadata fidelity is explicit.**  Candidate/target ``metadata`` may carry
  ERIE's own :class:`~erie.api.evidence.Evidence` (both reference adapters
  place one there) or plain JSON-native values.  Evidence round-trips
  through an explicit tagged encoding; anything else fails loudly at save
  rather than silently degrading the record — the same strictness
  ``FileEvidenceStore`` applies to durable evidence.

- **Identity is preserved, never minted.**  ``persist_execution`` returns the
  execution's own deterministic ``answer_id``; loading rebuilds every
  artifact with the ids it was stored under.  No replacement identities, no
  normalization.

- **Loading reads history — it never re-answers.**  Reconstruction performs
  no retrieval, no planning, no binding, no sufficiency, no understanding,
  readiness, or rendering, and requires no provider.  What ERIE established
  then is what comes back, even if the external source has changed since.

Repository semantics follow the established first-party repositories
(``DocketRepository`` / ``FileDocketRepository``): executions are keyed by
their deterministic answer id, saving the same execution twice is a no-op,
saving different content under an existing id is a conflict — never a
silent overwrite — and the file store writes atomically and validates on
load, so a corrupted or forged store fails clearly.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from datetime import datetime
from math import isfinite
from operator import attrgetter
from pathlib import Path
from typing import Any, cast

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.intelligence import InferenceResult
from erie.application.exceptions import (
    ExecutionConflictError,
    ExecutionPersistenceError,
)
from erie.application.execution import ExecutionTarget, QuestionExecution
from erie.docket import (
    Docket,
    DocketError,
    attach_docket_to_answer,
    canonical_docket_id,
    docket_from_record,
    docket_to_record,
)
from erie.shared.durable import durable_atomic_replace, read_published_text
from erie.shared.filelock import exclusive_file_lock
from erie.target import (
    TargetError,
    active_target_from_record,
    active_target_to_record,
)
from erie.target.retrieval import (
    AnswerReadinessState,
    RenderedAnswerState,
    RunState,
    StepResultState,
    SufficiencyState,
    SupportedAnswerDraftState,
    answer_readiness_packet_from_record,
    answer_readiness_packet_to_record,
    answer_trace_export_from_record,
    answer_trace_export_to_record,
    canonical_answer_trace_export_id,
    canonical_binding_id,
    canonical_candidate_id,
    canonical_draft_id,
    canonical_fragment_id,
    canonical_ingredient_id,
    canonical_packet_id,
    canonical_reason_id,
    canonical_rendered_answer_id,
    canonical_report_id,
    canonical_retrieval_seed_id,
    canonical_understanding_id,
    rendered_answer_from_record,
    rendered_answer_to_record,
    retrieval_run_from_record,
    retrieval_run_to_record,
    understanding_report_from_record,
    understanding_report_to_record,
)

__all__ = [
    "ExecutionConflictError",
    "ExecutionPersistenceError",
    "ExecutionRepository",
    "FORMAT_NAME",
    "FileExecutionRepository",
    "SCHEMA_VERSION",
    "load_execution",
    "persist_execution",
    "question_execution_from_record",
    "question_execution_to_record",
]

FORMAT_NAME = "erie.execution.store"
SCHEMA_VERSION = 1

# The one tagged shape allowed inside metadata: ERIE's own Evidence value.
_EVIDENCE_TAG = "__erie_evidence__"


def _reject_json_constant(value: str) -> Any:
    """Reject non-standard JSON constants such as NaN and Infinity."""
    raise ValueError(f"non-standard JSON constant {value!r} is not permitted.")


# ─── metadata value codec ──────────────────────────────────────────────────


def _encode_value(value: Any) -> Any:
    """Make a record value JSON-ready without losing anything.

    JSON-native values pass through untouched; :class:`Evidence` (ERIE's
    public type, which carries a ``datetime``) is encoded through an
    explicit tagged record.  Any other non-JSON value — an opaque provider
    object, a tuple, a non-finite float, a non-string dict key — raises
    instead of being coerced, so a record is either preserved exactly or
    never written.
    """
    if isinstance(value, Evidence):
        reference = value.reference
        return {
            _EVIDENCE_TAG: {
                "content": value.content,
                "reference": {
                    "source_id": reference.source_id,
                    "location": reference.location,
                    "acquired_at": reference.acquired_at.isoformat(),
                },
                "metadata": _encode_value(value.metadata),
            }
        }
    if isinstance(value, dict):
        if list(value.keys()) == [_EVIDENCE_TAG]:
            raise ExecutionPersistenceError(
                "execution record metadata uses the reserved Evidence tag "
                "as a plain dictionary key."
            )
        encoded: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ExecutionPersistenceError(
                    f"execution record dictionary keys must be strings, got {key!r}."
                )
            encoded[key] = _encode_value(item)
        return encoded
    if isinstance(value, list):
        return [_encode_value(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not isfinite(value):
            raise ExecutionPersistenceError(
                f"cannot persist non-finite float {value!r} in an execution record."
            )
        return value
    raise ExecutionPersistenceError(
        f"cannot persist a value of type {type(value).__name__} in an "
        "execution record; only JSON-native values and erie.api Evidence "
        "round-trip losslessly."
    )


def _decode_value(value: Any) -> Any:
    """Reverse :func:`_encode_value` exactly, or fail clearly."""
    if isinstance(value, dict):
        if list(value.keys()) == [_EVIDENCE_TAG]:
            payload = value[_EVIDENCE_TAG]
            if not isinstance(payload, dict):
                raise ExecutionPersistenceError(
                    "execution record evidence value must be an object."
                )
            content = payload.get("content")
            reference = payload.get("reference")
            metadata = payload.get("metadata")
            if not isinstance(content, str):
                raise ExecutionPersistenceError(
                    "execution record evidence content must be a string."
                )
            if not isinstance(reference, dict):
                raise ExecutionPersistenceError(
                    "execution record evidence reference must be an object."
                )
            if not isinstance(metadata, dict):
                raise ExecutionPersistenceError(
                    "execution record evidence metadata must be an object."
                )
            source_id = reference.get("source_id")
            location = reference.get("location")
            acquired_at = reference.get("acquired_at")
            if not isinstance(source_id, str) or not isinstance(location, str):
                raise ExecutionPersistenceError(
                    "execution record evidence reference fields must be strings."
                )
            if not isinstance(acquired_at, str):
                raise ExecutionPersistenceError(
                    "execution record evidence acquired_at must be a string."
                )
            try:
                parsed_at = datetime.fromisoformat(acquired_at)
            except ValueError:
                raise ExecutionPersistenceError(
                    f"execution record evidence acquired_at is invalid: {acquired_at!r}."
                ) from None
            return Evidence(
                content=content,
                reference=EvidenceReference(
                    source_id=source_id,
                    location=location,
                    acquired_at=parsed_at,
                ),
                metadata=dict(_decode_value(metadata)),
            )
        return {key: _decode_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode_value(item) for item in value]
    if isinstance(value, float) and not isfinite(value):
        raise ExecutionPersistenceError(
            f"execution record contains non-finite float {value!r}."
        )
    return value


# ─── coherence ─────────────────────────────────────────────────────────────


# Draft states share their readiness state's value except where the draft
# layer renames the two terminal-ready states (established by the readiness
# -> draft mapping in ``erie.target.retrieval.draft``).
_READINESS_TO_DRAFT_VALUES: dict[str, str] = {
    AnswerReadinessState.READY.value: SupportedAnswerDraftState.DRAFT_READY.value,
    AnswerReadinessState.NOT_READY.value: SupportedAnswerDraftState.CANNOT_ANSWER.value,
    AnswerReadinessState.BLOCKED_CONTRADICTION.value: SupportedAnswerDraftState.BLOCKED_CONTRADICTION.value,
    AnswerReadinessState.BLOCKED_STALE.value: SupportedAnswerDraftState.BLOCKED_STALE.value,
    AnswerReadinessState.BLOCKED_AMBIGUOUS.value: SupportedAnswerDraftState.BLOCKED_AMBIGUOUS.value,
    AnswerReadinessState.BLOCKED_MISSING_DISCRIMINATOR.value: SupportedAnswerDraftState.BLOCKED_MISSING_DISCRIMINATOR.value,
    AnswerReadinessState.BLOCKED_INSUFFICIENT_EVIDENCE.value: SupportedAnswerDraftState.BLOCKED_INSUFFICIENT_EVIDENCE.value,
    AnswerReadinessState.NO_ACTION.value: SupportedAnswerDraftState.NO_ACTION.value,
}


def _assert_coherent(execution: QuestionExecution) -> None:
    """Reject an execution whose artifacts disagree about the same identity.

    Each owning package validates its own artifact; only the record that
    binds them together can catch a mixture assembled from different
    executions.  Reconstructibility is checked here too: anything load will
    rebuild (the docketed answer) must match what is being saved, so a
    record is written only when it can be read back exactly.
    """
    target_ids = {
        execution.run.target_id,
        execution.understanding.target_id,
        execution.readiness.target_id,
        execution.answer.target_id,
        execution.trace.target_id,
    }
    if len(target_ids) != 1:
        raise ExecutionPersistenceError(
            "execution record mixes artifacts from different targets: "
            f"{sorted(target_ids)}."
        )
    has_question = bool(execution.target_input.question)
    has_target = execution.target_input.target is not None
    if has_question == has_target:
        raise ExecutionPersistenceError(
            "execution record needs exactly one of a question or a target."
        )
    if has_target and execution.target_input.target is not None:
        if execution.target_input.target.target_id != execution.run.target_id:
            raise ExecutionPersistenceError(
                "execution record's target does not match the run's target."
            )
    if (
        execution.readiness.understanding_report_id != execution.understanding.report_id
        or execution.answer.understanding_report_id != execution.understanding.report_id
    ):
        raise ExecutionPersistenceError(
            "execution record mixes artifacts from different understanding reports."
        )
    if execution.trace.answer_id != execution.answer.answer_id:
        raise ExecutionPersistenceError(
            "execution record's trace does not belong to its answer."
        )
    if execution.docket.retrieval_context_id != execution.run.run_id:
        raise ExecutionPersistenceError(
            "execution record's docket does not reference its retrieval run."
        )
    if execution.answer.answer_id not in execution.docket.derived_output_ids:
        raise ExecutionPersistenceError(
            "execution record's docket does not derive its answer."
        )
    if execution.docketed != _docketed_answer(execution.answer.text, execution.docket):
        raise ExecutionPersistenceError(
            "execution record's docketed answer cannot be rebuilt from its "
            "answer and docket."
        )
    _assert_run_shape(execution)
    _assert_readiness_identity(execution)
    _assert_answer_identity(execution)
    _assert_trace_identity(execution)
    _assert_docket_composition(execution)


def _assert_run_shape(execution: QuestionExecution) -> None:
    """Reject a run whose summary numbers contradict its own step results.

    ``total_candidates`` counts only COMPLETE-step candidates; EMPTY and
    FAILED steps contribute none (the executor's own contract).
    """
    run = execution.run
    complete_candidates = sum(
        len(step.candidates)
        for step in run.step_results
        if step.state == StepResultState.COMPLETE
    )
    if run.total_candidates != complete_candidates:
        raise ExecutionPersistenceError(
            "execution record's run counts "
            f"{run.total_candidates} total candidates but its COMPLETE steps "
            f"hold {complete_candidates}."
        )
    if run.failed_count != sum(
        1 for step in run.step_results if step.state == StepResultState.FAILED
    ):
        raise ExecutionPersistenceError(
            "execution record's run failed_count contradicts its step results."
        )
    if run.empty_count != sum(
        1 for step in run.step_results if step.state == StepResultState.EMPTY
    ):
        raise ExecutionPersistenceError(
            "execution record's run empty_count contradicts its step results."
        )
    if run.state == RunState.NO_PLAN and run.step_results:
        raise ExecutionPersistenceError(
            "execution record's run claims no plan but holds step results."
        )
    if run.state == RunState.PARTIAL and run.failed_count == 0:
        raise ExecutionPersistenceError(
            "execution record's run claims a partial run without a failed step."
        )
    if run.state == RunState.COMPLETE and run.failed_count:
        raise ExecutionPersistenceError(
            "execution record's run claims completion despite failed steps."
        )
    seen_candidate_ids: set[str] = set()
    for step in run.step_results:
        if step.state != StepResultState.COMPLETE and step.candidates:
            raise ExecutionPersistenceError(
                "execution record's non-complete retrieval steps cannot carry "
                "candidates."
            )
        for candidate in step.candidates:
            if (
                candidate.target_id != run.target_id
                or candidate.plan_id != run.plan_id
                or candidate.step_id != step.step_id
            ):
                raise ExecutionPersistenceError(
                    "execution record's candidate provenance does not match "
                    "its run and step."
                )
            try:
                expected_candidate_id = canonical_candidate_id(
                    step.step_id,
                    candidate.source_reference,
                    candidate.content_reference,
                )
            except Exception as exc:
                raise ExecutionPersistenceError(
                    "execution record contains an invalid candidate identity: "
                    f"{exc}"
                ) from None
            if candidate.candidate_id != expected_candidate_id:
                raise ExecutionPersistenceError(
                    "execution record's candidate_id does not match its "
                    "step, source, and content references."
                )
            if candidate.candidate_id in seen_candidate_ids:
                raise ExecutionPersistenceError(
                    "execution record repeats a candidate_id."
                )
            seen_candidate_ids.add(candidate.candidate_id)


def _assert_readiness_identity(execution: QuestionExecution) -> None:
    """Re-derive the readiness packet's stored ids from stored inputs.

    Every derivation reads fields the record already holds — this is a
    validation, not a stage re-run: no retrieval, no understanding, no
    provider.
    """
    readiness = execution.readiness
    understanding = execution.understanding
    if understanding.sufficiency_report_id != canonical_report_id(
        execution.run.plan_id, execution.run.run_id
    ):
        raise ExecutionPersistenceError(
            "execution record's sufficiency report_id does not match its "
            "stored plan and run."
        )
    if understanding.report_id != canonical_understanding_id(
        understanding.sufficiency_report_id
    ):
        raise ExecutionPersistenceError(
            "execution record's understanding report_id does not match its "
            "stored sufficiency report."
        )
    if readiness.seed_id != canonical_retrieval_seed_id(
        execution.understanding.report_id
    ):
        raise ExecutionPersistenceError(
            "execution record's readiness seed_id does not match its "
            "understanding report."
        )
    if readiness.packet_id != canonical_packet_id(
        readiness.seed_id, readiness.readiness_state.value
    ):
        raise ExecutionPersistenceError(
            "execution record's readiness packet_id does not match its "
            "stored seed and readiness state."
        )
    ingredient_ids: set[str] = set()
    for ingredient in readiness.answer_ingredients:
        expected = canonical_ingredient_id(ingredient.criterion_id, readiness.seed_id)
        if ingredient.ingredient_id != expected:
            raise ExecutionPersistenceError(
                "execution record's answer ingredient for criterion "
                f"{ingredient.criterion_id!r} does not match its stored id."
            )
        if ingredient.ingredient_id in ingredient_ids:
            raise ExecutionPersistenceError(
                "execution record's readiness packet repeats ingredient "
                f"{ingredient.ingredient_id!r}."
            )
        ingredient_ids.add(ingredient.ingredient_id)
    criteria_by_id = {
        summary.criterion_id: summary
        for summary in execution.understanding.criterion_summaries
    }
    if len(criteria_by_id) != len(execution.understanding.criterion_summaries):
        raise ExecutionPersistenceError(
            "execution record's understanding report repeats a criterion."
        )
    expected_satisfied = tuple(
        sorted(
            summary.criterion_id
            for summary in execution.understanding.criterion_summaries
            if summary.sufficiency_state == SufficiencyState.SUFFICIENT
        )
    )
    expected_unresolved = tuple(
        sorted(
            summary.criterion_id
            for summary in execution.understanding.criterion_summaries
            if summary.sufficiency_state != SufficiencyState.SUFFICIENT
        )
    )
    if readiness.satisfied_criterion_ids != expected_satisfied:
        raise ExecutionPersistenceError(
            "execution record's satisfied criteria do not match its "
            "understanding report."
        )
    if readiness.unresolved_criterion_ids != expected_unresolved:
        raise ExecutionPersistenceError(
            "execution record's unresolved criteria do not match its "
            "understanding report."
        )
    for summary in execution.understanding.criterion_summaries:
        if summary.sufficiency_state != SufficiencyState.SUFFICIENT:
            if summary.criterion_id in ingredient_ids:
                raise ExecutionPersistenceError(
                    "execution record grants an ingredient to insufficient "
                    f"criterion {summary.criterion_id!r}."
                )
            if summary.criterion_id not in readiness.unresolved_criterion_ids:
                raise ExecutionPersistenceError(
                    "execution record's unresolved criteria omit "
                    f"{summary.criterion_id!r}."
                )
        else:
            if summary.criterion_id not in readiness.satisfied_criterion_ids:
                raise ExecutionPersistenceError(
                    "execution record's satisfied criteria omit "
                    f"{summary.criterion_id!r}."
                )
            ingredients = tuple(
                item
                for item in readiness.answer_ingredients
                if item.criterion_id == summary.criterion_id
            )
            if len(ingredients) != 1:
                raise ExecutionPersistenceError(
                    "execution record's satisfied criterion "
                    f"{summary.criterion_id!r} must have exactly one "
                    "answer ingredient."
                )
            ingredient = ingredients[0]
            if (
                ingredient.criterion_description != summary.criterion_description
                or ingredient.criterion_kind != summary.criterion_kind
                or ingredient.required != summary.required
                or ingredient.sufficiency_state != summary.sufficiency_state
                or ingredient.summary != summary.summary
            ):
                raise ExecutionPersistenceError(
                    "execution record's answer ingredient for criterion "
                    f"{summary.criterion_id!r} disagrees with its "
                    "understanding summary."
                )
            # The ingredient's evidence lists are the record's own
            # derivations: the *supporting* candidates for a sufficient
            # criterion (the evidence that established it, OCME 032), the
            # full bound set otherwise — sorted, with one binding per
            # carried candidate re-derived from the pair.
            carried = (
                summary.supporting_candidate_ids
                if summary.sufficiency_state.value == "sufficient"
                else summary.candidate_ids
            )
            expected_candidate_ids = tuple(sorted(carried))
            expected_binding_ids = tuple(
                sorted(
                    canonical_binding_id(candidate_id, summary.criterion_id)
                    for candidate_id in carried
                )
            )
            if (
                tuple(ingredient.evidence_candidate_ids) != expected_candidate_ids
                or tuple(ingredient.binding_ids) != expected_binding_ids
            ):
                raise ExecutionPersistenceError(
                    "execution record's ingredient for criterion "
                    f"{summary.criterion_id!r} does not carry the evidence "
                    "its understanding report attributes to that criterion."
                )
        summary_ref = criteria_by_id[summary.criterion_id]
        if len(summary_ref.binding_ids) != len(summary_ref.candidate_ids):
            raise ExecutionPersistenceError(
                "execution record's understanding report does not pair one "
                f"binding per candidate for criterion {summary.criterion_id!r}."
            )
        for binding_id, candidate_id in zip(
            summary_ref.binding_ids, summary_ref.candidate_ids
        ):
            if binding_id != canonical_binding_id(candidate_id, summary.criterion_id):
                raise ExecutionPersistenceError(
                    "execution record's understanding report cites binding "
                    f"{binding_id!r} that does not bind candidate "
                    f"{candidate_id!r} to criterion {summary.criterion_id!r}."
                )
        if summary_ref.supporting_candidate_ids and not set(
            summary_ref.supporting_candidate_ids
        ).issubset(set(summary_ref.candidate_ids)):
            raise ExecutionPersistenceError(
                "execution record's understanding report cites supporting "
                f"candidates {summary_ref.supporting_candidate_ids!r} that "
                f"were never bound to criterion {summary.criterion_id!r}."
            )
    if len(readiness.answer_ingredients) != len(
        {ingredient.criterion_id for ingredient in readiness.answer_ingredients}
    ):
        raise ExecutionPersistenceError(
            "execution record's readiness packet carries two ingredients "
            "for one criterion."
        )
    run_candidates = {
        candidate.candidate_id
        for step in execution.run.step_results
        for candidate in step.candidates
    }
    for summary in execution.understanding.criterion_summaries:
        unknown = [
            candidate_id
            for candidate_id in summary.candidate_ids
            if candidate_id not in run_candidates
        ]
        if unknown:
            raise ExecutionPersistenceError(
                "execution record's understanding report cites candidates "
                f"{unknown!r} the run never retrieved."
            )


def _assert_answer_identity(execution: QuestionExecution) -> None:
    """Re-derive the answer's stored ids from stored inputs."""
    answer = execution.answer
    readiness = execution.readiness
    draft_state_value = _READINESS_TO_DRAFT_VALUES[readiness.readiness_state.value]
    if answer.draft_id != canonical_draft_id(readiness.packet_id, draft_state_value):
        raise ExecutionPersistenceError(
            "execution record's answer draft_id does not match its "
            "readiness packet and state."
        )
    if answer.answer_id != canonical_rendered_answer_id(
        answer.draft_id, answer.state.value
    ):
        raise ExecutionPersistenceError(
            "execution record's answer_id does not match its stored draft and state."
        )
    packet_ids = {
        ingredient.ingredient_id for ingredient in readiness.answer_ingredients
    }
    if answer.state == RenderedAnswerState.ANSWERED:
        if not answer.fragment_ids:
            raise ExecutionPersistenceError(
                "execution record claims an answer with no supporting fragments."
            )
        expected_fragments = tuple(
            sorted(
                canonical_fragment_id(ingredient_id, readiness.packet_id)
                for ingredient_id in packet_ids
            )
        )
        if tuple(answer.fragment_ids) != expected_fragments:
            raise ExecutionPersistenceError(
                "execution record's answer fragments do not correspond to "
                "its stored readiness ingredients."
            )
        expected_text = "\n".join(
            ingredient.summary
            for ingredient in sorted(
                readiness.answer_ingredients, key=attrgetter("ingredient_id")
            )
        )
        if answer.text != expected_text:
            raise ExecutionPersistenceError(
                "execution record's answer text is not the one its stored "
                "ingredients render."
            )
        if answer.cannot_answer_reason_ids:
            raise ExecutionPersistenceError(
                "execution record's answered answer carries refusal reasons."
            )
    else:
        if answer.fragment_ids:
            raise ExecutionPersistenceError(
                "execution record's refusal carries answer fragments."
            )
        draft_state_value = _READINESS_TO_DRAFT_VALUES[readiness.readiness_state.value]
        if (
            answer.state == RenderedAnswerState.CANNOT_ANSWER
            and readiness.readiness_state != AnswerReadinessState.NOT_READY
        ):
            # Blocked refusals project one reason per stored blocker, in
            # blocker_id order; each reason id is derivable from the
            # blocker, packet, and mapped draft state the record holds.
            expected_reason_ids = tuple(
                canonical_reason_id(
                    blocker.blocker_id,
                    readiness.packet_id,
                    draft_state_value,
                )
                for blocker in sorted(readiness.blockers, key=attrgetter("blocker_id"))
            )
            if tuple(answer.cannot_answer_reason_ids) != expected_reason_ids:
                raise ExecutionPersistenceError(
                    "execution record's refusal reasons do not correspond "
                    "to its stored blockers."
                )
            if not answer.cannot_answer_reason_ids:
                raise ExecutionPersistenceError(
                    "execution record refuses to answer without any recorded blocker."
                )


def _assert_trace_identity(execution: QuestionExecution) -> None:
    """Re-derive the trace export's stored ids from stored inputs."""
    trace = execution.trace
    answer = execution.answer
    if trace.export_id != canonical_answer_trace_export_id(
        answer.answer_id, trace.state.value
    ):
        raise ExecutionPersistenceError(
            "execution record's trace export_id does not match its stored "
            "answer and state."
        )
    if (
        trace.draft_id != answer.draft_id
        or trace.packet_id != answer.packet_id
        or trace.retrieval_seed_id != answer.retrieval_seed_id
        or trace.state.value != answer.state.value
        or trace.text != answer.text
        or trace.source_refs != answer.source_refs
        or trace.trace_refs != answer.trace_refs
        or trace.fragment_ids != answer.fragment_ids
        or trace.cannot_answer_reason_ids != answer.cannot_answer_reason_ids
        or trace.reason != answer.reason
        or trace.understanding_report_id != answer.understanding_report_id
    ):
        raise ExecutionPersistenceError(
            "execution record's trace does not export its stored answer."
        )


def _assert_docket_composition(execution: QuestionExecution) -> None:
    """Re-derive the docket's composition from the execution's artifacts.

    The application facade composes one docket per execution: every
    COMPLETE-step candidate contributes its content and source reference,
    the label is the executed target's intent description (canonicalized
    by the docket), the retrieval context is the run, and unresolved items
    are the understanding report's unresolved gaps.  A record whose docket
    disagrees with its own artifacts is rejected rather than loaded.
    """
    candidates = tuple(
        candidate
        for step in execution.run.step_results
        if step.state == StepResultState.COMPLETE
        for candidate in step.candidates
    )
    docket = execution.docket
    expected_members = tuple(
        sorted({candidate.content_reference for candidate in candidates})
    )
    if tuple(docket.member_evidence_ids) != expected_members:
        raise ExecutionPersistenceError(
            "execution record's docket members do not correspond to the "
            "evidence its run retrieved."
        )
    expected_sources = tuple(
        sorted({candidate.source_reference for candidate in candidates})
    )
    if tuple(docket.source_ids) != expected_sources:
        raise ExecutionPersistenceError(
            "execution record's docket sources do not correspond to the "
            "evidence its run retrieved."
        )
    if docket.unresolved != tuple(sorted(set(execution.understanding.unresolved_gaps))):
        raise ExecutionPersistenceError(
            "execution record's docket unresolved items do not match its "
            "understanding report's unresolved gaps."
        )
    label = (
        execution.target_input.question
        if execution.target_input.target is None
        else execution.target_input.target.intent.description
    )
    if docket.target != label.lower().strip():
        raise ExecutionPersistenceError(
            "execution record's docket is not labeled for its target."
        )
    expected_docket_id = canonical_docket_id(
        docket.target,
        docket.member_evidence_ids,
        retrieval_context_id=docket.retrieval_context_id,
        parent_docket_id=docket.parent_docket_id,
        revision=docket.revision,
    )
    if docket.docket_id != expected_docket_id:
        raise ExecutionPersistenceError(
            "execution record's docket_id does not match its stored composition."
        )


def _docketed_answer(text: str, docket: Docket) -> Any:
    """The docketed answer a load will rebuild from persisted parts."""
    return attach_docket_to_answer(
        InferenceResult(output=text, evidence=EvidenceSet()),
        docket,
    )


# ─── the execution record ──────────────────────────────────────────────────


def question_execution_to_record(execution: QuestionExecution) -> dict[str, Any]:
    """Serialize a completed execution into a deterministic, JSON-ready record.

    Composes the owning packages' record functions — this coordinator
    converts no domain semantics of its own — then encodes metadata values
    (see :func:`_encode_value`) so the result is exactly what
    ``json.dumps`` can write without losing anything.  The execution is
    validated as coherent first: a record whose artifacts disagree about
    identity is rejected rather than written.
    """
    if not isinstance(execution, QuestionExecution):
        raise ExecutionPersistenceError(
            "question_execution_to_record requires a QuestionExecution."
        )
    _assert_coherent(execution)
    target = execution.target_input.target
    record: dict[str, Any] = {
        "target_input": {
            "question": execution.target_input.question,
            "target": (None if target is None else active_target_to_record(target)),
        },
        "run": retrieval_run_to_record(execution.run),
        "understanding": understanding_report_to_record(execution.understanding),
        "readiness": answer_readiness_packet_to_record(execution.readiness),
        "answer": rendered_answer_to_record(execution.answer),
        "trace": answer_trace_export_to_record(execution.trace),
        "docket": docket_to_record(execution.docket),
    }
    return cast(dict[str, Any], _encode_value(record))


def question_execution_from_record(record: Any) -> QuestionExecution:
    """Rebuild a validated execution from a persisted record.

    Reconstruction only: no retrieval, no planning, no cognition stage runs,
    and no identity is re-derived — every artifact comes back with the ids
    it was stored under.  Malformed or cross-inconsistent records fail with
    :class:`ExecutionPersistenceError` instead of entering the system.
    """
    if not isinstance(record, dict):
        raise ExecutionPersistenceError("an execution record must be an object.")
    try:
        decoded = _decode_value(record)
        target_input_raw = decoded.get("target_input")
        if not isinstance(target_input_raw, dict):
            raise ValueError("execution record target_input must be an object.")
        question = target_input_raw.get("question")
        if not isinstance(question, str):
            raise ValueError("execution record target_input question must be a string.")
        target_raw = target_input_raw.get("target")
        if target_raw is not None and not isinstance(target_raw, dict):
            raise ValueError("execution record target must be an object or null.")
        if (not question) == (target_raw is None):
            raise ValueError(
                "execution record needs exactly one of a question or a target."
            )

        parts: dict[str, dict[str, Any]] = {}
        for name in ("run", "understanding", "readiness", "answer", "trace", "docket"):
            part = decoded.get(name)
            if not isinstance(part, dict):
                raise ValueError(f"execution record {name} must be an object.")
            parts[name] = part

        answer = rendered_answer_from_record(parts["answer"])
        docket = docket_from_record(parts["docket"])
        execution = QuestionExecution(
            target_input=ExecutionTarget(
                question=question,
                target=(
                    None
                    if target_raw is None
                    else active_target_from_record(target_raw)
                ),
            ),
            run=retrieval_run_from_record(parts["run"]),
            understanding=understanding_report_from_record(parts["understanding"]),
            readiness=answer_readiness_packet_from_record(parts["readiness"]),
            answer=answer,
            trace=answer_trace_export_from_record(parts["trace"]),
            docket=docket,
            docketed=_docketed_answer(answer.text, docket),
        )
    except ExecutionPersistenceError:
        raise
    except (DocketError, TargetError) as exc:
        # Owning-package serializers and validators raise their domain
        # errors; at this boundary a record failure is an execution
        # persistence failure — never a leak of one package's exception
        # type through another's documented contract.
        raise ExecutionPersistenceError(
            f"execution record failed artifact validation: {exc}"
        ) from None
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ExecutionPersistenceError(
            f"execution record is malformed: {exc}"
        ) from None
    _assert_coherent(execution)
    return execution


# ─── repository ────────────────────────────────────────────────────────────


class ExecutionRepository(ABC):
    """Port for durable execution records.

    Executions are keyed by their deterministic ``answer_id`` — the id
    :func:`persist_execution` returns.  Saving the same execution twice is
    a no-op; saving different content under an existing id fails as a
    conflict — a repository never silently overwrites history.  Reads are
    by id with explicit absence (``None``).
    """

    @abstractmethod
    def save(self, execution: QuestionExecution) -> None:
        """Persist a completed execution record."""

    @abstractmethod
    def get(self, execution_id: str) -> QuestionExecution | None:
        """Load an execution by id, or ``None`` when absent."""


class FileExecutionRepository(ExecutionRepository):
    """A durable :class:`ExecutionRepository` backed by a single JSON file.

    Persistence format and semantics follow the established first-party
    repositories (``FileDocketRepository`` / ``FileEvidenceStore``):

    - deterministic, versioned, inspectable JSON (no pickle, no opaque
      runtime state), keyed by ``answer_id``;
    - records are deserialized through
      :func:`question_execution_from_record`, which re-validates artifact
      coherence, so a corrupted or forged store file fails clearly on load;
    - rewritten atomically on every save (sibling temporary file, then
      atomic replace), and the in-memory state changes only after the
      durable write succeeds — a failed save leaves the store exactly as
      it was;
    - saves from independent instances (or processes) are serialized on an
      exclusive lock file beside the store, and every save reconciles
      against the *current durable state* before publishing — a stale
      instance never silently deletes a record another instance
      successfully persisted.  Same id + same content stays a no-op;
      same id + different content raises :class:`ExecutionConflictError`.
    """

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._executions: dict[str, QuestionExecution] = {}
        if self._path.exists():
            self._load()

    def save(self, execution: QuestionExecution) -> None:
        """Persist a completed execution record.

        Saves are serialized across independent instances and processes on
        an exclusive lock file beside the store.  The save always operates
        on the *current durable state*, never constructor-time memory: a
        stale instance reconciles (re-loading records it has not seen)
        instead of overwriting them.  An identical execution already
        stored is a no-op; different content under the same answer id
        raises :class:`ExecutionConflictError` — history is never silently
        overwritten.  Memory is committed only after the durable write
        succeeds.
        """
        if not isinstance(execution, QuestionExecution):
            raise ExecutionPersistenceError(
                "FileExecutionRepository.save requires a QuestionExecution."
            )
        snapshot = question_execution_from_record(
            question_execution_to_record(execution)
        )
        lock_path = self._path.with_name(self._path.name + ".lock")
        with exclusive_file_lock(lock_path):
            # Reconcile against current durable state: another instance may
            # have successfully saved since this one was constructed.
            if self._path.exists():
                self._load()
            existing = self._executions.get(snapshot.answer_id)
            if existing is not None:
                if existing == snapshot:
                    return
                raise ExecutionConflictError(
                    "execution_conflict: repository already contains "
                    f"answer_id {snapshot.answer_id!r} with different content."
                )
            staged = dict(self._executions)
            staged[snapshot.answer_id] = snapshot
            records = {
                key: question_execution_to_record(staged[key])
                for key in sorted(staged)
            }
            self._write(records)
            self._executions = staged

    def get(self, execution_id: str) -> QuestionExecution | None:
        """Load an isolated execution snapshot, or ``None`` when absent."""
        execution = self._executions.get(execution_id)
        if execution is None:
            return None
        return question_execution_from_record(
            question_execution_to_record(execution)
        )

    def _write(self, records: dict[str, dict[str, Any]]) -> None:
        payload: dict[str, Any] = {
            "format": FORMAT_NAME,
            "schema_version": SCHEMA_VERSION,
            "executions": records,
        }
        try:
            text = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
        except (TypeError, ValueError) as exc:
            raise ExecutionPersistenceError(
                f"cannot serialize execution store {self._path}: {exc}"
            ) from None
        # Concurrent writers must not share one temporary path: two saves
        # writing the same sibling ``.tmp`` can interleave and publish a torn
        # store. Each write gets a per-writer unique temporary file, so every
        # ``os.replace`` publishes one whole, self-consistent document.
        # Durable atomic publication (OCME 014): unique temp, write,
        # flush, fsync the contents, atomic replace, then best-available
        # directory durability — all before this save reports success.
        try:
            durable_atomic_replace(self._path, text.encode("utf-8"))
        except OSError as exc:
            raise ExecutionPersistenceError(
                f"cannot persist execution store {self._path}: {exc}"
            ) from None

    def _load(self) -> None:
        try:
            raw = read_published_text(self._path)
        except OSError as exc:
            raise ExecutionPersistenceError(
                f"cannot read execution store {self._path}: {exc}"
            ) from None
        try:
            data = json.loads(raw, parse_constant=_reject_json_constant)
        except ValueError as exc:
            raise ExecutionPersistenceError(
                f"execution store {self._path} is malformed: {exc}"
            ) from None
        if not isinstance(data, dict) or data.get("format") != FORMAT_NAME:
            raise ExecutionPersistenceError(
                f"execution store {self._path} has an unsupported format."
            )
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise ExecutionPersistenceError(
                f"execution store {self._path} has unsupported schema version "
                f"{version!r}; expected {SCHEMA_VERSION}."
            )
        executions = data.get("executions")
        if not isinstance(executions, dict):
            raise ExecutionPersistenceError(
                "execution store records must be an object."
            )
        loaded: dict[str, QuestionExecution] = {}
        for key, record in executions.items():
            if not isinstance(key, str):
                raise ExecutionPersistenceError("execution store keys must be strings.")
            if not isinstance(record, dict):
                raise ExecutionPersistenceError(
                    f"execution store record {key!r} must be an object."
                )
            execution = question_execution_from_record(record)
            if execution.answer_id != key:
                raise ExecutionPersistenceError(
                    f"execution store key {key!r} does not match record "
                    f"answer_id {execution.answer_id!r}."
                )
            loaded[key] = execution
        self._executions = loaded


# ─── application-facing operations ─────────────────────────────────────────


def persist_execution(
    execution: QuestionExecution, repository: ExecutionRepository
) -> str:
    """Save a completed execution; return its identity for later loading.

    Saves the execution that already occurred: no retrieval, no stage
    recomputation, no provider call — the repository stores the artifacts
    the execution already holds.  The returned id is the execution's own
    deterministic ``answer_id``: a canonical identity preserved inside the
    record, never a replacement identity minted for storage.
    """
    if not isinstance(execution, QuestionExecution):
        raise ExecutionPersistenceError(
            "persist_execution requires a QuestionExecution."
        )
    _assert_coherent(execution)
    repository.save(execution)
    return execution.answer_id


def load_execution(
    execution_id: str, repository: ExecutionRepository
) -> QuestionExecution | None:
    """Reconstruct a persisted execution by its identity.

    Reading history only: no provider is consulted and no cognition stage
    runs — a load never re-answers the question.  Returns ``None`` for an
    unknown id (explicit absence, matching the repository convention).
    """
    if not isinstance(execution_id, str) or not execution_id:
        raise ExecutionPersistenceError(
            "a non-empty execution id is required to load an execution, "
            f"got {execution_id!r}."
        )
    return repository.get(execution_id)
