"""Retrieval understanding seed — portable investigation state for cognitive substrates.

``build_retrieval_understanding_seed`` projects a deterministic
:class:`UnderstandingReport` into a compact, traceable seed object that can be
carried forward into Scratch, answer generation, Piggyback Seed construction,
and future ARCHE-facing cognition.

The seed is *transport*, not *reasoning*.  It does not answer the user, does
not mutate the target, plan, run, bindings, sufficiency report, or
understanding report, and does not promote investigation state into final
truth.  All IDs are deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from erie.target.identity import SCHEMA_VERSION
from erie.target.models import TargetState
from erie.target.retrieval.identity import (
    canonical_binding_id,
    canonical_retrieval_seed_id,
    canonical_sufficiency_id,
)
from erie.target.retrieval.sufficiency import SufficiencyState
from erie.target.retrieval.understanding import (
    CriterionUnderstanding,
    EvidenceUnderstanding,
    UnderstandingNextAction,
    UnderstandingReport,
)

__all__ = [
    "RetrievalCriterionSeed",
    "RetrievalEvidenceSeed",
    "RetrievalUnderstandingSeed",
    "SeedTrace",
    "build_retrieval_understanding_seed",
    "retrieval_seed_from_record",
    "retrieval_seed_to_record",
]


@dataclass(frozen=True)
class SeedTrace:
    """Deterministic trace from seed material back to retrieval artifacts.

    Every field that is not applicable to the specific seed object is set to
    an empty string — the trace is always structurally complete, preserving
    the full walkable path.
    """

    target_id: str = ""
    criterion_id: str = ""
    plan_id: str = ""
    step_id: str = ""
    run_id: str = ""
    candidate_id: str = ""
    binding_id: str = ""
    sufficiency_id: str = ""
    understanding_report_id: str = ""


@dataclass(frozen=True)
class RetrievalCriterionSeed:
    """Compact seed representation of one criterion's investigation state."""

    criterion_id: str
    criterion_description: str
    criterion_kind: str
    required: bool
    blocking: bool
    alternative_group: str
    sufficiency_state: SufficiencyState
    evidence_candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    contradicting_candidate_ids: tuple[str, ...]
    stale_candidate_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    summary: str
    unresolved_reason: str
    trace: SeedTrace


@dataclass(frozen=True)
class RetrievalEvidenceSeed:
    """Compact seed representation of one evidence candidate."""

    candidate_id: str
    criterion_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    step_id: str
    retrieval_mode: str
    evidence_kind: str
    source_reference: str
    sufficiency_role: str
    summary: str
    trace: SeedTrace


@dataclass(frozen=True)
class RetrievalUnderstandingSeed:
    """Portable, deterministic seed carrying retrieval investigation state.

    This object is the Piggyback Seed integration boundary for ERIE-005 through
    ERIE-008.  It carries the understanding report's conclusions as structured
    seed material — never as final truth.
    """

    seed_id: str
    target_id: str
    target_objective: str
    target_state: TargetState
    understanding_report_id: str
    plan_id: str
    run_id: str
    sufficiency_report_id: str
    next_action: UnderstandingNextAction
    reason: str
    satisfied_criterion_ids: tuple[str, ...]
    unresolved_criterion_ids: tuple[str, ...]
    contradictory_criterion_ids: tuple[str, ...]
    stale_criterion_ids: tuple[str, ...]
    ambiguous_criterion_ids: tuple[str, ...]
    missing_discriminator_criterion_ids: tuple[str, ...]
    criterion_seeds: tuple[RetrievalCriterionSeed, ...]
    evidence_seeds: tuple[RetrievalEvidenceSeed, ...]
    failed_step_ids: tuple[str, ...]
    empty_step_ids: tuple[str, ...]
    modes_attempted: tuple[str, ...]
    trace: SeedTrace
    schema_version: int = SCHEMA_VERSION


def _build_criterion_seed(
    criterion: CriterionUnderstanding,
    understanding: UnderstandingReport,
) -> RetrievalCriterionSeed:
    """Project a CriterionUnderstanding into a RetrievalCriterionSeed.

    ``evidence_candidate_ids`` carries the candidates that *support* the
    criterion when it is sufficient — its supporting_candidate_ids — and
    the full bound candidate set otherwise (OCME 032).  An ingredient is
    what an answer is built from, so a sufficient criterion must not
    present candidates that did not establish its proposition as if they
    had.  Bound-but-unsupported candidates stay inspectable on the
    evidence seeds and on the run.
    """
    sufficiency_id = canonical_sufficiency_id(
        criterion.criterion_id,
        criterion.sufficiency_state.value,
        criterion.candidate_ids,
    )

    supporting_ids = (
        criterion.supporting_candidate_ids
        if criterion.sufficiency_state is SufficiencyState.SUFFICIENT
        else criterion.candidate_ids
    )
    binding_ids = tuple(
        sorted(
            canonical_binding_id(candidate_id, criterion.criterion_id)
            for candidate_id in supporting_ids
        )
    )

    trace = SeedTrace(
        target_id=understanding.target_id,
        criterion_id=criterion.criterion_id,
        plan_id=understanding.plan_id,
        run_id=understanding.run_id,
        sufficiency_id=sufficiency_id,
        understanding_report_id=understanding.report_id,
    )

    return RetrievalCriterionSeed(
        criterion_id=criterion.criterion_id,
        criterion_description=criterion.criterion_description,
        criterion_kind=criterion.criterion_kind,
        required=criterion.required,
        blocking=criterion.blocking,
        alternative_group=criterion.alternative_group,
        sufficiency_state=criterion.sufficiency_state,
        evidence_candidate_ids=tuple(sorted(supporting_ids)),
        binding_ids=binding_ids,
        contradicting_candidate_ids=tuple(
            sorted(criterion.contradicting_candidate_ids)
        ),
        stale_candidate_ids=tuple(sorted(criterion.stale_candidate_ids)),
        missing_evidence=tuple(sorted(criterion.missing_evidence)),
        summary=criterion.summary,
        unresolved_reason=criterion.unresolved_reason,
        trace=trace,
    )


def _build_evidence_seed(
    evidence: EvidenceUnderstanding,
    understanding: UnderstandingReport,
) -> RetrievalEvidenceSeed:
    """Project an EvidenceUnderstanding into a RetrievalEvidenceSeed."""
    binding_ids = tuple(
        sorted(
            canonical_binding_id(evidence.candidate_id, cid)
            for cid in evidence.criterion_ids
        )
    )

    trace = SeedTrace(
        target_id=understanding.target_id,
        step_id=evidence.step_id,
        run_id=understanding.run_id,
        candidate_id=evidence.candidate_id,
        understanding_report_id=understanding.report_id,
    )

    return RetrievalEvidenceSeed(
        candidate_id=evidence.candidate_id,
        criterion_ids=tuple(sorted(evidence.criterion_ids)),
        binding_ids=binding_ids,
        step_id=evidence.step_id,
        retrieval_mode=evidence.retrieval_mode,
        evidence_kind=evidence.evidence_kind,
        source_reference=evidence.source_reference,
        sufficiency_role=evidence.sufficiency_role,
        summary=evidence.summary,
        trace=trace,
    )


def _compute_criterion_id_lists(
    criterion_summaries: tuple[CriterionUnderstanding, ...],
) -> tuple[
    tuple[str, ...],
    tuple[str, ...],
]:
    """Return (satisfied_ids, unresolved_ids) sorted for determinism."""
    satisfied: list[str] = []
    unresolved: list[str] = []
    for cs in criterion_summaries:
        if cs.sufficiency_state == SufficiencyState.SUFFICIENT:
            satisfied.append(cs.criterion_id)
        else:
            unresolved.append(cs.criterion_id)
    return tuple(sorted(satisfied)), tuple(sorted(unresolved))


def build_retrieval_understanding_seed(
    understanding: UnderstandingReport,
) -> RetrievalUnderstandingSeed:
    """Project an UnderstandingReport into a portable RetrievalUnderstandingSeed.

    The seed carries:
    - target objective and id;
    - understanding, plan, run, and sufficiency report ids;
    - next action and reason;
    - satisfied, unresolved, contradictory, stale, ambiguous, and
      missing-discriminator criterion ids;
    - per-criterion and per-evidence seed projections with traceability;
    - failed/empty step ids and attempted retrieval modes.

    The seed does **not** mutate the understanding report or any of its
    nested objects.
    """
    if understanding is None:
        raise ValueError(
            "Cannot build retrieval understanding seed from None."
        )

    seed_id = canonical_retrieval_seed_id(understanding.report_id)

    criterion_seeds = tuple(
        _build_criterion_seed(cs, understanding)
        for cs in understanding.criterion_summaries
    )
    evidence_seeds = tuple(
        _build_evidence_seed(es, understanding)
        for es in understanding.evidence_summaries
    )

    satisfied_ids, unresolved_ids = _compute_criterion_id_lists(
        understanding.criterion_summaries
    )

    retrieval = understanding.retrieval_summary
    trace = SeedTrace(
        target_id=understanding.target_id,
        plan_id=understanding.plan_id,
        run_id=understanding.run_id,
        understanding_report_id=understanding.report_id,
    )

    return RetrievalUnderstandingSeed(
        seed_id=seed_id,
        target_id=understanding.target_id,
        target_objective=understanding.target_description,
        target_state=understanding.target_state,
        understanding_report_id=understanding.report_id,
        plan_id=understanding.plan_id,
        run_id=understanding.run_id,
        sufficiency_report_id=understanding.sufficiency_report_id,
        next_action=understanding.next_action,
        reason=understanding.reason,
        satisfied_criterion_ids=satisfied_ids,
        unresolved_criterion_ids=unresolved_ids,
        contradictory_criterion_ids=understanding.contradictions,
        stale_criterion_ids=understanding.stale_evidence,
        ambiguous_criterion_ids=understanding.ambiguities,
        missing_discriminator_criterion_ids=understanding.missing_discriminators,
        criterion_seeds=criterion_seeds,
        evidence_seeds=evidence_seeds,
        failed_step_ids=retrieval.failed_step_ids,
        empty_step_ids=retrieval.empty_step_ids,
        modes_attempted=retrieval.modes_used,
        trace=trace,
    )


def retrieval_seed_to_record(
    seed: RetrievalUnderstandingSeed,
) -> dict[str, Any]:
    """Serialize a RetrievalUnderstandingSeed into a deterministic record.

    Follows the explicit-record serialization convention used by
    :mod:`erie.docket.serialization` — tuples become lists, enums become
    their string values.
    """
    if not isinstance(seed, RetrievalUnderstandingSeed):
        raise ValueError("retrieval_seed_to_record requires a RetrievalUnderstandingSeed.")

    return {
        "seed_id": seed.seed_id,
        "target_id": seed.target_id,
        "target_objective": seed.target_objective,
        "target_state": seed.target_state.value,
        "understanding_report_id": seed.understanding_report_id,
        "plan_id": seed.plan_id,
        "run_id": seed.run_id,
        "sufficiency_report_id": seed.sufficiency_report_id,
        "next_action": seed.next_action.value,
        "reason": seed.reason,
        "satisfied_criterion_ids": list(seed.satisfied_criterion_ids),
        "unresolved_criterion_ids": list(seed.unresolved_criterion_ids),
        "contradictory_criterion_ids": list(seed.contradictory_criterion_ids),
        "stale_criterion_ids": list(seed.stale_criterion_ids),
        "ambiguous_criterion_ids": list(seed.ambiguous_criterion_ids),
        "missing_discriminator_criterion_ids": list(seed.missing_discriminator_criterion_ids),
        "criterion_seeds": [
            {
                "criterion_id": cs.criterion_id,
                "criterion_description": cs.criterion_description,
                "criterion_kind": cs.criterion_kind,
                "required": cs.required,
                "blocking": cs.blocking,
                "alternative_group": cs.alternative_group,
                "sufficiency_state": cs.sufficiency_state.value,
                "evidence_candidate_ids": list(cs.evidence_candidate_ids),
                "binding_ids": list(cs.binding_ids),
                "contradicting_candidate_ids": list(cs.contradicting_candidate_ids),
                "stale_candidate_ids": list(cs.stale_candidate_ids),
                "missing_evidence": list(cs.missing_evidence),
                "summary": cs.summary,
                "unresolved_reason": cs.unresolved_reason,
                "trace": _trace_to_record(cs.trace),
            }
            for cs in seed.criterion_seeds
        ],
        "evidence_seeds": [
            {
                "candidate_id": es.candidate_id,
                "criterion_ids": list(es.criterion_ids),
                "binding_ids": list(es.binding_ids),
                "step_id": es.step_id,
                "retrieval_mode": es.retrieval_mode,
                "evidence_kind": es.evidence_kind,
                "source_reference": es.source_reference,
                "sufficiency_role": es.sufficiency_role,
                "summary": es.summary,
                "trace": _trace_to_record(es.trace),
            }
            for es in seed.evidence_seeds
        ],
        "failed_step_ids": list(seed.failed_step_ids),
        "empty_step_ids": list(seed.empty_step_ids),
        "modes_attempted": list(seed.modes_attempted),
        "trace": _trace_to_record(seed.trace),
        "schema_version": seed.schema_version,
    }


def _trace_to_record(trace: SeedTrace) -> dict[str, Any]:
    return {
        "target_id": trace.target_id,
        "criterion_id": trace.criterion_id,
        "plan_id": trace.plan_id,
        "step_id": trace.step_id,
        "run_id": trace.run_id,
        "candidate_id": trace.candidate_id,
        "binding_id": trace.binding_id,
        "sufficiency_id": trace.sufficiency_id,
        "understanding_report_id": trace.understanding_report_id,
    }


def _record_to_trace(record: Mapping[str, object]) -> SeedTrace:
    return SeedTrace(
        target_id=str(record.get("target_id", "")),
        criterion_id=str(record.get("criterion_id", "")),
        plan_id=str(record.get("plan_id", "")),
        step_id=str(record.get("step_id", "")),
        run_id=str(record.get("run_id", "")),
        candidate_id=str(record.get("candidate_id", "")),
        binding_id=str(record.get("binding_id", "")),
        sufficiency_id=str(record.get("sufficiency_id", "")),
        understanding_report_id=str(record.get("understanding_report_id", "")),
    )


def _string_list(record: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list):
        raise ValueError(f"seed record {name} must be a list of strings.")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"seed record {name} must contain only strings.")
    return tuple(value)


def retrieval_seed_from_record(
    record: Mapping[str, object],
) -> RetrievalUnderstandingSeed:
    """Rebuild a RetrievalUnderstandingSeed from a persisted record.

    Unknown keys are ignored.  All fields are validated through the frozen
    dataclass bounds.
    """
    if not isinstance(record, Mapping):
        raise ValueError("a retrieval seed record must be an object.")

    criterion_seeds_data = record.get("criterion_seeds", [])
    if not isinstance(criterion_seeds_data, list):
        raise ValueError("criterion_seeds must be a list.")

    criterion_seeds: list[RetrievalCriterionSeed] = []
    for item in criterion_seeds_data:
        if not isinstance(item, Mapping):
            raise ValueError("each criterion seed must be an object.")
        criterion_seeds.append(
            RetrievalCriterionSeed(
                criterion_id=str(item.get("criterion_id", "")),
                criterion_description=str(item.get("criterion_description", "")),
                criterion_kind=str(item.get("criterion_kind", "")),
                required=bool(item.get("required", False)),
                blocking=bool(item.get("blocking", False)),
                alternative_group=str(item.get("alternative_group", "")),
                sufficiency_state=SufficiencyState(
                    str(item.get("sufficiency_state", SufficiencyState.INSUFFICIENT))
                ),
                evidence_candidate_ids=_string_list(item, "evidence_candidate_ids"),
                binding_ids=_string_list(item, "binding_ids"),
                contradicting_candidate_ids=_string_list(item, "contradicting_candidate_ids"),
                stale_candidate_ids=_string_list(item, "stale_candidate_ids"),
                missing_evidence=_string_list(item, "missing_evidence"),
                summary=str(item.get("summary", "")),
                unresolved_reason=str(item.get("unresolved_reason", "")),
                trace=_record_to_trace(
                    _get_mapping(item, "trace")
                ),
            )
        )

    evidence_seeds_data = record.get("evidence_seeds", [])
    if not isinstance(evidence_seeds_data, list):
        raise ValueError("evidence_seeds must be a list.")

    evidence_seeds: list[RetrievalEvidenceSeed] = []
    for item in evidence_seeds_data:
        if not isinstance(item, Mapping):
            raise ValueError("each evidence seed must be an object.")
        evidence_seeds.append(
            RetrievalEvidenceSeed(
                candidate_id=str(item.get("candidate_id", "")),
                criterion_ids=_string_list(item, "criterion_ids"),
                binding_ids=_string_list(item, "binding_ids"),
                step_id=str(item.get("step_id", "")),
                retrieval_mode=str(item.get("retrieval_mode", "")),
                evidence_kind=str(item.get("evidence_kind", "")),
                source_reference=str(item.get("source_reference", "")),
                sufficiency_role=str(item.get("sufficiency_role", "")),
                summary=str(item.get("summary", "")),
                trace=_record_to_trace(
                    _get_mapping(item, "trace")
                ),
            )
        )

    trace_record = _get_mapping(record, "trace")
    sv = record.get("schema_version", SCHEMA_VERSION)
    schema_version = sv if isinstance(sv, int) else SCHEMA_VERSION

    return RetrievalUnderstandingSeed(
        seed_id=str(record.get("seed_id", "")),
        target_id=str(record.get("target_id", "")),
        target_objective=str(record.get("target_objective", "")),
        target_state=TargetState(
            str(record.get("target_state", TargetState.UNKNOWN))
        ),
        understanding_report_id=str(record.get("understanding_report_id", "")),
        plan_id=str(record.get("plan_id", "")),
        run_id=str(record.get("run_id", "")),
        sufficiency_report_id=str(record.get("sufficiency_report_id", "")),
        next_action=UnderstandingNextAction(
            str(record.get("next_action", UnderstandingNextAction.WAIT))
        ),
        reason=str(record.get("reason", "")),
        satisfied_criterion_ids=_string_list(record, "satisfied_criterion_ids"),
        unresolved_criterion_ids=_string_list(record, "unresolved_criterion_ids"),
        contradictory_criterion_ids=_string_list(record, "contradictory_criterion_ids"),
        stale_criterion_ids=_string_list(record, "stale_criterion_ids"),
        ambiguous_criterion_ids=_string_list(record, "ambiguous_criterion_ids"),
        missing_discriminator_criterion_ids=_string_list(
            record, "missing_discriminator_criterion_ids"
        ),
        criterion_seeds=tuple(criterion_seeds),
        evidence_seeds=tuple(evidence_seeds),
        failed_step_ids=_string_list(record, "failed_step_ids"),
        empty_step_ids=_string_list(record, "empty_step_ids"),
        modes_attempted=_string_list(record, "modes_attempted"),
        trace=_record_to_trace(trace_record),
        schema_version=schema_version,
    )


def _get_mapping(
    record: Mapping[str, object], key: str
) -> Mapping[str, object]:
    """Get a sub-mapping from a record, returning empty Mapping if absent/invalid."""
    val = record.get(key)
    if isinstance(val, Mapping):
        return val
    return {}
