"""Retrieval execution — executes retrieval plans and records results.

``execute_retrieval_plan`` takes a :class:`RetrievalPlan` and a
:class:`RetrievalAdapter`, runs each step through the adapter, and produces
a :class:`RetrievalRun` containing :class:`RetrievalStepResult` objects.

The executor does not retrieve, rank, or judge sufficiency.  It does not
mutate the plan or the target.  It records what each step returned and
augments candidates with plan context (target_id, plan_id, step_id).
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from erie.target.retrieval.adapter import RetrievalAdapter, RetrievalError
from erie.target.retrieval.identity import (
    canonical_candidate_id,
    canonical_run_id,
)
from erie.target.retrieval.models import (
    PlanState,
    RetrievalPlan,
    RetrievalStep,
)

__all__ = [
    "EvidenceCandidate",
    "RetrievalRun",
    "StepResultState",
    "RunState",
    "execute_retrieval_plan",
    "retrieval_run_from_record",
    "retrieval_run_to_record",
]


class StepResultState(StrEnum):
    """The outcome of executing a single retrieval step."""

    PENDING = "pending"
    COMPLETE = "complete"
    EMPTY = "empty"
    FAILED = "failed"


class RunState(StrEnum):
    """The overall state of a retrieval run."""

    COMPLETE = "complete"
    PARTIAL = "partial"
    NO_PLAN = "no_plan"


@dataclass(frozen=True)
class EvidenceCandidate:
    """A retrieved item that may help satisfy one or more criteria.

    ``candidate_id`` is deterministic (rcand_ prefix).  ``target_id``,
    ``plan_id``, and ``step_id`` are set by the executor from the step,
    not by the adapter — ERIE controls provenance linkage.
    """

    candidate_id: str
    target_id: str
    plan_id: str
    step_id: str
    source_reference: str
    content_reference: str
    excerpt: str
    evidence_kind: str
    retrieval_mode: str
    matched_terms: tuple[str, ...]
    provenance: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalStepResult:
    """The result of executing one retrieval step.

    ``candidates`` is always populated for COMPLETE state.  For EMPTY,
    it is ().  For FAILED, ``error_message`` explains the failure.
    """

    step_id: str
    state: StepResultState
    candidates: tuple[EvidenceCandidate, ...] = ()
    error_message: str = ""
    empty_reason: str = ""


@dataclass(frozen=True)
class RetrievalRun:
    """The full execution result for a retrieval plan.

    ``run_id`` is deterministic from ``plan_id``.  ``step_results``
    preserves plan order.  ``total_candidates`` counts only COMPLETE-step
    candidates; EMPTY and FAILED steps contribute 0.
    """

    run_id: str
    target_id: str
    plan_id: str
    step_results: tuple[RetrievalStepResult, ...]
    total_candidates: int
    failed_count: int
    empty_count: int
    state: RunState


def _enrich_candidate(
    candidate: EvidenceCandidate,
    step: RetrievalStep,
) -> EvidenceCandidate:
    """Validate candidate identity and attach authoritative step context.

    The adapter may set the target/plan/step fields, but the executor
    overrides them so candidates cannot forge provenance linkage.
    """
    if not isinstance(candidate, EvidenceCandidate):
        raise TypeError("retrieval adapters must return EvidenceCandidate objects.")
    for name in (
        "candidate_id",
        "source_reference",
        "content_reference",
        "excerpt",
        "evidence_kind",
        "retrieval_mode",
        "provenance",
    ):
        if not isinstance(getattr(candidate, name), str):
            raise TypeError(f"candidate {name} must be a string.")
    if not isinstance(candidate.matched_terms, tuple) or not all(
        isinstance(term, str) for term in candidate.matched_terms
    ):
        raise TypeError("candidate matched_terms must be a tuple of strings.")
    if not isinstance(candidate.metadata, dict):
        raise TypeError("candidate metadata must be a dictionary.")
    expected_id = canonical_candidate_id(
        step.step_id,
        candidate.source_reference,
        candidate.content_reference,
    )
    if candidate.candidate_id != expected_id:
        raise ValueError(
            f"candidate_id {candidate.candidate_id!r} does not match its "
            "step, source, and content references."
        )
    return replace(
        candidate,
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
    )


def execute_retrieval_plan(
    plan: RetrievalPlan,
    adapter: RetrievalAdapter,
) -> RetrievalRun:
    """Execute every step in a retrieval plan through the adapter.

    - COMPLETE/EMPTY plans produce a no-op run (NO_PLAN state).
    - Each PENDING step is sent to the adapter.
    - Adapter failures are caught per-step — including failures raised
      while iterating the returned sequence — so a malformed or
      partially-materializing return records that step FAILED instead of
      crashing the run.  Other steps are unaffected.
    - Candidates are enriched with plan context from the step.
    """
    if plan is None:
        raise ValueError("Cannot execute a None plan.")
    if adapter is None:
        raise ValueError("An adapter is required.")

    if plan.state in (PlanState.COMPLETE, PlanState.EMPTY):
        return RetrievalRun(
            run_id=canonical_run_id(plan.plan_id),
            target_id=plan.target_id,
            plan_id=plan.plan_id,
            step_results=(),
            total_candidates=0,
            failed_count=0,
            empty_count=0,
            state=RunState.NO_PLAN,
        )

    step_results: list[RetrievalStepResult] = []
    total_candidates = 0
    failed_count = 0
    empty_count = 0

    for step in plan.steps:
        try:
            raw = adapter.retrieve(step)
            # Duplicate candidate ids are kept as returned: repetition
            # gains no epistemic confidence, and docket composition
            # canonicalizes members to a sorted-unique set, so the
            # compilation identity is unaffected. (Failing the step here
            # would discard good evidence over a harmless repetition.)
            candidates = tuple(_enrich_candidate(c, step) for c in raw)
        except RetrievalError as exc:
            failed_count += 1
            step_results.append(
                RetrievalStepResult(
                    step_id=step.step_id,
                    state=StepResultState.FAILED,
                    error_message=str(exc),
                )
            )
            continue
        except Exception as exc:
            failed_count += 1
            step_results.append(
                RetrievalStepResult(
                    step_id=step.step_id,
                    state=StepResultState.FAILED,
                    error_message=f"{type(exc).__name__}: {exc}",
                )
            )
            continue

        total_candidates += len(candidates)

        if not candidates:
            empty_count += 1
            step_results.append(
                RetrievalStepResult(
                    step_id=step.step_id,
                    state=StepResultState.EMPTY,
                    empty_reason="adapter returned no candidates",
                )
            )
        else:
            step_results.append(
                RetrievalStepResult(
                    step_id=step.step_id,
                    state=StepResultState.COMPLETE,
                    candidates=candidates,
                )
            )

    state = RunState.PARTIAL if failed_count > 0 else RunState.COMPLETE

    return RetrievalRun(
        run_id=canonical_run_id(plan.plan_id),
        target_id=plan.target_id,
        plan_id=plan.plan_id,
        step_results=tuple(step_results),
        total_candidates=total_candidates,
        failed_count=failed_count,
        empty_count=empty_count,
        state=state,
    )


# ─── serialization ──────────────────────────────────────────────────────
# Explicit record conversion (the boundary established by
# :mod:`erie.docket.serialization`): tuples become lists, enums become
# their values.  Candidate ``metadata`` is opaque provider data and is
# carried verbatim — values that are not JSON-native are encoded by the
# record layer that persists the run (see :mod:`erie.application.persistence`),
# never by this function.  A rebuild restores the run exactly as recorded;
# nothing is recomputed.


def _record_str(record: Mapping[str, object], name: str) -> str:
    value = record.get(name)
    if not isinstance(value, str):
        raise ValueError(f"run record {name} must be a string.")
    return value


def _record_int(record: Mapping[str, object], name: str) -> int:
    value = record.get(name)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"run record {name} must be an integer.")
    return value


def _record_str_list(record: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"run record {name} must be a list of strings.")
    return tuple(value)


def _candidate_to_record(candidate: EvidenceCandidate) -> dict[str, object]:
    return {
        "candidate_id": candidate.candidate_id,
        "target_id": candidate.target_id,
        "plan_id": candidate.plan_id,
        "step_id": candidate.step_id,
        "source_reference": candidate.source_reference,
        "content_reference": candidate.content_reference,
        "excerpt": candidate.excerpt,
        "evidence_kind": candidate.evidence_kind,
        "retrieval_mode": candidate.retrieval_mode,
        "matched_terms": list(candidate.matched_terms),
        "provenance": candidate.provenance,
        "metadata": deepcopy(candidate.metadata),
    }


def _candidate_from_record(record: object) -> EvidenceCandidate:
    if not isinstance(record, Mapping):
        raise ValueError("run record candidate must be an object.")
    metadata = record.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("run record candidate metadata must be an object.")
    return EvidenceCandidate(
        candidate_id=_record_str(record, "candidate_id"),
        target_id=_record_str(record, "target_id"),
        plan_id=_record_str(record, "plan_id"),
        step_id=_record_str(record, "step_id"),
        source_reference=_record_str(record, "source_reference"),
        content_reference=_record_str(record, "content_reference"),
        excerpt=_record_str(record, "excerpt"),
        evidence_kind=_record_str(record, "evidence_kind"),
        retrieval_mode=_record_str(record, "retrieval_mode"),
        matched_terms=_record_str_list(record, "matched_terms"),
        provenance=_record_str(record, "provenance"),
        metadata=deepcopy(metadata),
    )


def _step_result_to_record(result: RetrievalStepResult) -> dict[str, object]:
    return {
        "step_id": result.step_id,
        "state": result.state.value,
        "candidates": [_candidate_to_record(c) for c in result.candidates],
        "error_message": result.error_message,
        "empty_reason": result.empty_reason,
    }


def _step_result_from_record(record: object) -> RetrievalStepResult:
    if not isinstance(record, Mapping):
        raise ValueError("run record step result must be an object.")
    candidates_raw = record.get("candidates")
    if not isinstance(candidates_raw, list):
        raise ValueError("run record step result candidates must be a list.")
    return RetrievalStepResult(
        step_id=_record_str(record, "step_id"),
        state=StepResultState(_record_str(record, "state")),
        candidates=tuple(_candidate_from_record(item) for item in candidates_raw),
        error_message=_record_str(record, "error_message"),
        empty_reason=_record_str(record, "empty_reason"),
    )


def retrieval_run_to_record(run: RetrievalRun) -> dict[str, Any]:
    """Serialize a :class:`RetrievalRun` into a deterministic record.

    The record holds every step result in plan order — each step's state,
    its candidates (excerpts, references, provenance, and provider metadata
    verbatim), and any failure or emptiness message — so a rebuild
    reproduces the exact retrieval outcome, provider trouble included.
    """
    if not isinstance(run, RetrievalRun):
        raise ValueError("retrieval_run_to_record requires a RetrievalRun.")
    return {
        "run_id": run.run_id,
        "target_id": run.target_id,
        "plan_id": run.plan_id,
        "step_results": [
            _step_result_to_record(result) for result in run.step_results
        ],
        "total_candidates": run.total_candidates,
        "failed_count": run.failed_count,
        "empty_count": run.empty_count,
        "state": run.state.value,
    }


def retrieval_run_from_record(record: Mapping[str, object]) -> RetrievalRun:
    """Rebuild a :class:`RetrievalRun` from a persisted record.

    Exact reconstruction: step states, candidates, excerpts, failure
    messages, and every counter are read back as stored — a FAILED step
    stays FAILED and an honest empty step stays empty.
    """
    if not isinstance(record, Mapping):
        raise ValueError("a run record must be an object.")
    step_results_raw = record.get("step_results")
    if not isinstance(step_results_raw, list):
        raise ValueError("run record step_results must be a list.")
    return RetrievalRun(
        run_id=_record_str(record, "run_id"),
        target_id=_record_str(record, "target_id"),
        plan_id=_record_str(record, "plan_id"),
        step_results=tuple(
            _step_result_from_record(item) for item in step_results_raw
        ),
        total_candidates=_record_int(record, "total_candidates"),
        failed_count=_record_int(record, "failed_count"),
        empty_count=_record_int(record, "empty_count"),
        state=RunState(_record_str(record, "state")),
    )
