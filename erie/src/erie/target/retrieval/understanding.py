"""Retrieval understanding reports — deterministic investigation summaries.

``build_retrieval_understanding_report`` assembles the artifacts from ERIE-005
(plan), ERIE-006 (execution + binding), and ERIE-007 (sufficiency) into a
single inspectable report that explains what ERIE was trying to determine,
what evidence it needed, what retrieval did, what was found, why it mattered,
which criteria are satisfied, which remain unresolved, and what to do next.

This module does not generate final answers.  It does not mutate the target,
plan, run, bindings, or sufficiency report.  All IDs are deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.target.models import (
    ActiveTarget,
    SatisfactionCriterion,
    TargetState,
)
from erie.target.retrieval.binding import EvidenceBinding
from erie.target.retrieval.execution import (
    EvidenceCandidate,
    RetrievalRun,
    StepResultState,
)
from erie.target.retrieval.identity import canonical_understanding_id
from erie.target.retrieval.models import RetrievalPlan
from erie.target.retrieval.semantics import (
    SufficiencyState,
    criterion_effectively_satisfied,
    required_or_blocking,
    required_temporal,
)
from erie.target.retrieval.sufficiency import (
    CriterionSufficiency,
    SufficiencyReport,
)

__all__ = [
    "CriterionUnderstanding",
    "EvidenceUnderstanding",
    "RetrievalUnderstanding",
    "UnderstandingNextAction",
    "UnderstandingReport",
    "build_retrieval_understanding_report",
    "understanding_report_from_record",
    "understanding_report_to_record",
]


class UnderstandingNextAction(StrEnum):
    """The deterministic next action indicated by a retrieval understanding report.

    These are understanding-level guidance states, distinct from
    ``NextCognitiveAction`` (which drives target lifecycle).  This enum answers
    *what kind of cognitive work the evidence state calls for next*.
    """

    ANSWER_READY = "answer_ready"
    RETRIEVE_MORE = "retrieve_more"
    ASK_USER = "ask_user"
    RESOLVE_CONTRADICTION = "resolve_contradiction"
    REFRESH_STALE_EVIDENCE = "refresh_stale_evidence"
    DISAMBIGUATE = "disambiguate"
    WAIT = "wait"
    NO_ACTION = "no_action"


# Metadata keys on EvidenceCandidate (matching sufficiency.py)
_CONTRADICTS_KEY = "contradicts"
_STALE_KEY = "stale"
_AMBIGUOUS_KEY = "ambiguous"
_DISAMBIGUATED_KEY = "disambiguated"


@dataclass(frozen=True)
class CriterionUnderstanding:
    """A compact, inspectable report for one satisfaction criterion.

    Explains the criterion's current state relative to the bound evidence,
    tracing every candidate back to the criterion that caused the search.
    """

    criterion_id: str
    criterion_description: str
    criterion_kind: str
    required: bool
    blocking: bool
    alternative_group: str
    sufficiency_state: SufficiencyState
    candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    supporting_candidate_ids: tuple[str, ...]
    contradicting_candidate_ids: tuple[str, ...]
    stale_candidate_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    summary: str
    unresolved_reason: str


@dataclass(frozen=True)
class RetrievalUnderstanding:
    """A compact report of what happened during retrieval execution.

    Summarizes the gap between planned intent and executed result without
    recomputing the run.
    """

    plan_id: str
    run_id: str
    planned_step_count: int
    executed_step_count: int
    empty_step_count: int
    failed_step_count: int
    candidate_count: int
    binding_count: int
    modes_used: tuple[str, ...]
    failed_step_ids: tuple[str, ...]
    empty_step_ids: tuple[str, ...]


@dataclass(frozen=True)
class EvidenceUnderstanding:
    """A compact report for one evidence candidate.

    Stays deterministic and metadata-driven — no semantic text summarization.
    """

    candidate_id: str
    step_id: str
    criterion_ids: tuple[str, ...]
    retrieval_mode: str
    evidence_kind: str
    source_reference: str
    sufficiency_role: str
    summary: str


@dataclass(frozen=True)
class UnderstandingReport:
    """A deterministic, inspectable investigation report.

    One report covers one target-directed retrieval cycle: what ERIE tried to
    determine, what it needed, what it retrieved, what mattered, what is
    satisfied, what is unresolved, and what to do next.

    The report is derived entirely from its inputs; it does not mutate the
    target, plan, run, bindings, or sufficiency report.
    """

    report_id: str
    target_id: str
    target_description: str
    target_state: TargetState
    plan_id: str
    run_id: str
    sufficiency_report_id: str
    criterion_summaries: tuple[CriterionUnderstanding, ...]
    retrieval_summary: RetrievalUnderstanding
    evidence_summaries: tuple[EvidenceUnderstanding, ...]
    unresolved_gaps: tuple[str, ...]
    contradictions: tuple[str, ...]
    stale_evidence: tuple[str, ...]
    ambiguities: tuple[str, ...]
    missing_discriminators: tuple[str, ...]
    next_action: UnderstandingNextAction
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _find_criterion_by_id(
    target: ActiveTarget,
    criterion_id: str,
) -> SatisfactionCriterion | None:
    for c in target.criteria:
        if c.criterion_id == criterion_id:
            return c
    return None


def _criterion_to_understanding(
    target: ActiveTarget,
    sufficiency: CriterionSufficiency,
) -> CriterionUnderstanding:
    """Build a CriterionUnderstanding from a CriterionSufficiency."""
    criterion = _find_criterion_by_id(target, sufficiency.criterion_id)

    required = criterion.required if criterion else True
    blocking = criterion.blocking if criterion else False
    alternative_group = criterion.alternative_group if criterion else ""
    description = sufficiency.criterion_description
    kind = sufficiency.criterion_kind

    state = sufficiency.state

    if state == SufficiencyState.SUFFICIENT:
        summary = "Sufficient"
        unresolved_reason = ""
    elif state == SufficiencyState.CONTRADICTORY:
        summary = f"Contradictory ({len(sufficiency.contradicting_candidate_ids)} candidate(s))"
        unresolved_reason = sufficiency.reason
    elif state == SufficiencyState.STALE:
        summary = f"Stale ({len(sufficiency.stale_candidate_ids)} candidate(s))"
        unresolved_reason = sufficiency.reason
    elif state == SufficiencyState.AMBIGUOUS:
        summary = "Ambiguous"
        unresolved_reason = sufficiency.reason
    elif state == SufficiencyState.MISSING_DISCRIMINATOR:
        summary = "Missing discriminator"
        unresolved_reason = sufficiency.reason
    else:
        # INSUFFICIENT
        if sufficiency.candidate_ids:
            summary = (
                f"Insufficient ({len(sufficiency.candidate_ids)} candidate(s) "
                f"but none satisfies the criterion)"
            )
        else:
            summary = "Insufficient (no evidence candidates)"
        unresolved_reason = sufficiency.reason

    return CriterionUnderstanding(
        criterion_id=sufficiency.criterion_id,
        criterion_description=description,
        criterion_kind=kind,
        required=required,
        blocking=blocking,
        alternative_group=alternative_group,
        sufficiency_state=state,
        candidate_ids=sufficiency.candidate_ids,
        binding_ids=sufficiency.binding_ids,
        supporting_candidate_ids=sufficiency.supporting_candidate_ids,
        contradicting_candidate_ids=sufficiency.contradicting_candidate_ids,
        stale_candidate_ids=sufficiency.stale_candidate_ids,
        missing_evidence=sufficiency.missing_evidence,
        summary=summary,
        unresolved_reason=unresolved_reason,
    )


def _build_retrieval_understanding(
    plan: RetrievalPlan,
    run: RetrievalRun,
    bindings: tuple[EvidenceBinding, ...],
) -> RetrievalUnderstanding:
    """Summarize what happened during retrieval execution."""
    step_lookup = {step.step_id: step for step in plan.steps}

    failed_step_ids: list[str] = []
    empty_step_ids: list[str] = []
    modes_used: set[str] = set()

    for sr in run.step_results:
        step = step_lookup.get(sr.step_id)
        if step is not None:
            modes_used.add(step.mode.value)
        if sr.state == StepResultState.FAILED:
            failed_step_ids.append(sr.step_id)
        elif sr.state == StepResultState.EMPTY:
            empty_step_ids.append(sr.step_id)

    planned_count = len(plan.steps)
    executed_count = len(run.step_results)

    return RetrievalUnderstanding(
        plan_id=run.plan_id,
        run_id=run.run_id,
        planned_step_count=planned_count,
        executed_step_count=executed_count,
        empty_step_count=run.empty_count,
        failed_step_count=run.failed_count,
        candidate_count=run.total_candidates,
        binding_count=len(bindings),
        modes_used=tuple(sorted(modes_used)),
        failed_step_ids=tuple(failed_step_ids),
        empty_step_ids=tuple(empty_step_ids),
    )


def _candidate_sufficiency_role(candidate: EvidenceCandidate) -> str:
    """Determine a candidate's sufficiency role from its metadata."""
    if candidate.metadata.get(_CONTRADICTS_KEY) is True:
        return "contradicting"
    if candidate.metadata.get(_STALE_KEY) is True:
        return "stale"
    if candidate.metadata.get(_AMBIGUOUS_KEY) is True:
        return "ambiguous"
    return "supporting"


def _collect_candidates(run: RetrievalRun) -> tuple[EvidenceCandidate, ...]:
    """Collect all candidates from a run, preserving step order."""
    result: list[EvidenceCandidate] = []
    for sr in run.step_results:
        if sr.state != StepResultState.COMPLETE:
            continue
        result.extend(sr.candidates)
    return tuple(result)


def _build_evidence_understanding(
    run: RetrievalRun,
    bindings: tuple[EvidenceBinding, ...],
) -> tuple[EvidenceUnderstanding, ...]:
    """Build evidence summaries from the run's candidates and bindings."""
    candidate_to_criteria: dict[str, list[str]] = {}
    for binding in bindings:
        candidate_to_criteria.setdefault(
            binding.candidate_id, []
        ).append(binding.criterion_id)

    candidates = _collect_candidates(run)

    summaries: list[EvidenceUnderstanding] = []
    for candidate in candidates:
        criterion_ids = tuple(
            sorted(candidate_to_criteria.get(candidate.candidate_id, []))
        )
        role = _candidate_sufficiency_role(candidate)
        summary = (
            f"evidence_kind={candidate.evidence_kind} "
            f"mode={candidate.retrieval_mode} "
            f"source={candidate.source_reference}"
        )

        summaries.append(
            EvidenceUnderstanding(
                candidate_id=candidate.candidate_id,
                step_id=candidate.step_id,
                criterion_ids=criterion_ids,
                retrieval_mode=candidate.retrieval_mode,
                evidence_kind=candidate.evidence_kind,
                source_reference=candidate.source_reference,
                sufficiency_role=role,
                summary=summary,
            )
        )

    return tuple(sorted(summaries, key=lambda e: e.candidate_id))


def _group_member_ids(
    target: ActiveTarget,
) -> dict[str, tuple[str, ...]]:
    """Map alternative_group -> ids of all criteria in that group."""
    members: dict[str, list[str]] = {}
    for criterion in target.criteria:
        if criterion.alternative_group:
            members.setdefault(
                criterion.alternative_group, []
            ).append(criterion.criterion_id)
    return {
        group: tuple(ids) for group, ids in members.items()
    }


def _derive_next_action(
    target: ActiveTarget,
    run: RetrievalRun,
    sufficiency_report: SufficiencyReport,
) -> UnderstandingNextAction:
    """Derive the next action deterministically from sufficiency state.

    Priority order:
    1. RESOLVE_CONTRADICTION — required/blocking contradictory with no sufficient alternative.
    2. REFRESH_STALE_EVIDENCE — required temporal criterion is stale.
    3. DISAMBIGUATE — required criterion ambiguous or missing a discriminator.
    4. RETRIEVE_MORE — required insufficient; retrieval paths have issues (failed/empty).
    5. ASK_USER — required insufficient; retrieval paths exhausted.
    6. ANSWER_READY — all required groups effectively satisfied.
    7. NO_ACTION — no criteria.
    8. WAIT — fallback.

    Alternative groups: if any member of a group is SUFFICIENT, the group is
    considered satisfied and its other members are skipped for contradiction,
    staleness, ambiguity, and insufficiency checks.
    """
    if not target.criteria:
        return UnderstandingNextAction.NO_ACTION

    eval_by_cid = {
        ev.criterion_id: ev for ev in sufficiency_report.criterion_evaluations
    }
    state_by_id = {cid: ev.state for cid, ev in eval_by_cid.items()}
    group_members = _group_member_ids(target)

    has_retrieval_issues = run.failed_count > 0 or run.empty_count > 0

    # Priority 1: Contradiction on required/blocking (group-aware)
    for c in target.criteria:
        if not required_or_blocking(c.required, c.blocking):
            continue
        if criterion_effectively_satisfied(
            c.criterion_id,
            c.alternative_group,
            state_by_id,
            group_members.get(c.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(c.criterion_id)
        if ev and ev.state == SufficiencyState.CONTRADICTORY:
            return UnderstandingNextAction.RESOLVE_CONTRADICTION

    # Priority 2: Stale required temporal (group-aware)
    for c in target.criteria:
        if not required_temporal(c.required, c.kind.value):
            continue
        if criterion_effectively_satisfied(
            c.criterion_id,
            c.alternative_group,
            state_by_id,
            group_members.get(c.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(c.criterion_id)
        if ev and ev.state == SufficiencyState.STALE:
            return UnderstandingNextAction.REFRESH_STALE_EVIDENCE

    # Priority 3: Ambiguous / missing discriminator on required (group-aware)
    for c in target.criteria:
        if not c.required:
            continue
        if criterion_effectively_satisfied(
            c.criterion_id,
            c.alternative_group,
            state_by_id,
            group_members.get(c.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(c.criterion_id)
        if ev and ev.state in (
            SufficiencyState.AMBIGUOUS,
            SufficiencyState.MISSING_DISCRIMINATOR,
        ):
            return UnderstandingNextAction.DISAMBIGUATE

    # Priority 4/5: Insufficient required (group-aware)
    has_required_insufficient = False
    for c in target.criteria:
        if not c.required:
            continue
        if criterion_effectively_satisfied(
            c.criterion_id,
            c.alternative_group,
            state_by_id,
            group_members.get(c.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(c.criterion_id)
        if ev and ev.state == SufficiencyState.INSUFFICIENT:
            has_required_insufficient = True

    if has_required_insufficient:
        if has_retrieval_issues:
            return UnderstandingNextAction.RETRIEVE_MORE
        return UnderstandingNextAction.ASK_USER

    # Priority 6: All required groups effectively satisfied
    required_ids = {
        c.criterion_id for c in target.criteria if c.required
    }
    if required_ids:
        all_required_resolved = all(
            criterion_effectively_satisfied(
                c.criterion_id,
                c.alternative_group,
                state_by_id,
                group_members.get(c.alternative_group, ()),
            )
            for c in target.criteria
            if c.required
        )
        if all_required_resolved:
            # Required-complete means answer-ready.  Unresolved optional
            # criteria are refinement gaps — reported in unresolved_gaps and
            # criterion summaries, never answer-blocking.  (The optional-only
            # all-sufficient rule lives in the branch below.)
            return UnderstandingNextAction.ANSWER_READY
    else:
        # Optional-only: answer-ready only when all optional criteria are sufficient
        all_sufficient = all(
            criterion_effectively_satisfied(
                c.criterion_id,
                c.alternative_group,
                state_by_id,
                group_members.get(c.alternative_group, ()),
            )
            for c in target.criteria
        )
        if all_sufficient:
            return UnderstandingNextAction.ANSWER_READY

    # Priority 8: Wait fallback
    return UnderstandingNextAction.WAIT


def _derive_next_action_reason(
    action: UnderstandingNextAction,
    target: ActiveTarget,
    sufficiency_report: SufficiencyReport,
) -> str:
    """Produce a human-readable reason for the chosen next action."""
    match action:
        case UnderstandingNextAction.RESOLVE_CONTRADICTION:
            ids = sufficiency_report.contradicted_criterion_ids
            return f"Contradiction on criterion(s): {', '.join(sorted(ids))}"
        case UnderstandingNextAction.REFRESH_STALE_EVIDENCE:
            ids = sufficiency_report.stale_criterion_ids
            return f"Stale evidence on criterion(s): {', '.join(sorted(ids))}"
        case UnderstandingNextAction.DISAMBIGUATE:
            ids = tuple(
                ev.criterion_id
                for ev in sufficiency_report.criterion_evaluations
                if ev.state in (
                    SufficiencyState.AMBIGUOUS,
                    SufficiencyState.MISSING_DISCRIMINATOR,
                )
            )
            return (
                f"Ambiguity or missing discriminator on criterion(s): "
                f"{', '.join(sorted(ids))}"
            )
        case UnderstandingNextAction.RETRIEVE_MORE:
            ids = tuple(
                ev.criterion_id
                for ev in sufficiency_report.criterion_evaluations
                if ev.state == SufficiencyState.INSUFFICIENT
            )
            return f"Insufficient evidence for criterion(s): {', '.join(sorted(ids))}"
        case UnderstandingNextAction.ASK_USER:
            ids = tuple(
                ev.criterion_id
                for ev in sufficiency_report.criterion_evaluations
                if ev.state == SufficiencyState.INSUFFICIENT
            )
            return (
                f"External input required for criterion(s): "
                f"{', '.join(sorted(ids))}"
            )
        case UnderstandingNextAction.ANSWER_READY:
            return "All required criteria are satisfied; evidence is sufficient."
        case UnderstandingNextAction.NO_ACTION:
            return "No criteria to investigate."
        case UnderstandingNextAction.WAIT:
            return "Waiting for further evidence or context."
        case _:
            return "Unable to determine next action."


def _derive_unresolved_gaps(
    sufficiency_report: SufficiencyReport,
) -> tuple[str, ...]:
    """Criterion ids that are insufficient (not contradictory/stale/ambiguous/missing_disc)."""
    return tuple(
        ev.criterion_id
        for ev in sufficiency_report.criterion_evaluations
        if ev.state == SufficiencyState.INSUFFICIENT
    )


def build_retrieval_understanding_report(
    target: ActiveTarget,
    plan: RetrievalPlan,
    run: RetrievalRun,
    bindings: tuple[EvidenceBinding, ...],
    sufficiency_report: SufficiencyReport,
) -> UnderstandingReport:
    """Build a deterministic understanding report from retrieval artifacts.

    Assembles the plan (ERIE-005), execution run and bindings (ERIE-006), and
    sufficiency report (ERIE-007) into one inspectable
    :class:`UnderstandingReport`.

    The report does not mutate *any* source object.  It uses the sufficiency
    report's per-criterion judgments rather than recomputing sufficiency from
    raw candidates.
    """
    if target is None:
        raise ValueError("Cannot build understanding report for None target.")
    if plan is None:
        raise ValueError("Cannot build understanding report for None plan.")
    if run is None:
        raise ValueError("Cannot build understanding report for None run.")
    if bindings is None:
        raise ValueError("Cannot build understanding report for None bindings.")
    if sufficiency_report is None:
        raise ValueError(
            "Cannot build understanding report for None sufficiency report."
        )
    if plan.target_id != target.target_id:
        raise ValueError(
            "Cannot build an understanding report from a plan for a different target."
        )
    if run.target_id != target.target_id or run.plan_id != plan.plan_id:
        raise ValueError(
            "Cannot build an understanding report from a run for different retrieval artifacts."
        )
    if (
        sufficiency_report.target_id != target.target_id
        or sufficiency_report.plan_id != plan.plan_id
        or sufficiency_report.run_id != run.run_id
    ):
        raise ValueError(
            "Cannot build an understanding report from a mismatched sufficiency report."
        )

    report_id = canonical_understanding_id(
        sufficiency_report.report_id
    )

    # Criterion summaries — preserve target criterion order
    criterion_summaries = tuple(
        _criterion_to_understanding(target, ev)
        for ev in sufficiency_report.criterion_evaluations
    )

    # Retrieval summary
    retrieval_summary = _build_retrieval_understanding(plan, run, bindings)

    # Evidence summaries
    evidence_summaries = _build_evidence_understanding(run, bindings)

    # Aggregate per-state criterion ids (sorted for determinism)
    unresolved_gaps = _derive_unresolved_gaps(sufficiency_report)
    contradictions = tuple(
        sorted(sufficiency_report.contradicted_criterion_ids)
    )
    stale_evidence = tuple(
        sorted(sufficiency_report.stale_criterion_ids)
    )
    ambiguities = tuple(
        sorted(sufficiency_report.ambiguous_criterion_ids)
    )
    missing_discriminators = tuple(
        sorted(sufficiency_report.missing_discriminator_criterion_ids)
    )

    next_action = _derive_next_action(target, run, sufficiency_report)
    reason = _derive_next_action_reason(
        next_action, target, sufficiency_report
    )

    return UnderstandingReport(
        report_id=report_id,
        target_id=target.target_id,
        target_description=target.intent.description,
        target_state=target.state,
        plan_id=plan.plan_id,
        run_id=run.run_id,
        sufficiency_report_id=sufficiency_report.report_id,
        criterion_summaries=criterion_summaries,
        retrieval_summary=retrieval_summary,
        evidence_summaries=evidence_summaries,
        unresolved_gaps=unresolved_gaps,
        contradictions=contradictions,
        stale_evidence=stale_evidence,
        ambiguities=ambiguities,
        missing_discriminators=missing_discriminators,
        next_action=next_action,
        reason=reason,
        metadata={
            "schema_version": 1,
            "overall_state": sufficiency_report.overall_state.value,
        },
    )


# ─── serialization ──────────────────────────────────────────────────────
# Explicit record conversion (the boundary established by
# :mod:`erie.docket.serialization`): tuples become lists, enums become
# their values, and ``metadata`` is carried verbatim.  A rebuild restores
# the report exactly as recorded — every per-criterion outcome, gap, and
# reason — with nothing recomputed.


def _record_str(record: Mapping[str, object], name: str) -> str:
    value = record.get(name)
    if not isinstance(value, str):
        raise ValueError(f"understanding record {name} must be a string.")
    return value


def _record_int(record: Mapping[str, object], name: str) -> int:
    value = record.get(name)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"understanding record {name} must be an integer.")
    return value


def _record_bool(record: Mapping[str, object], name: str) -> bool:
    value = record.get(name)
    if not isinstance(value, bool):
        raise ValueError(f"understanding record {name} must be a boolean.")
    return value


def _record_str_list(record: Mapping[str, object], name: str) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"understanding record {name} must be a list of strings.")
    return tuple(value)


def _criterion_summary_to_record(
    summary: CriterionUnderstanding,
) -> dict[str, object]:
    return {
        "criterion_id": summary.criterion_id,
        "criterion_description": summary.criterion_description,
        "criterion_kind": summary.criterion_kind,
        "required": summary.required,
        "blocking": summary.blocking,
        "alternative_group": summary.alternative_group,
        "sufficiency_state": summary.sufficiency_state.value,
        "candidate_ids": list(summary.candidate_ids),
        "binding_ids": list(summary.binding_ids),
        "supporting_candidate_ids": list(summary.supporting_candidate_ids),
        "contradicting_candidate_ids": list(
            summary.contradicting_candidate_ids
        ),
        "stale_candidate_ids": list(summary.stale_candidate_ids),
        "missing_evidence": list(summary.missing_evidence),
        "summary": summary.summary,
        "unresolved_reason": summary.unresolved_reason,
    }


def _criterion_summary_from_record(record: object) -> CriterionUnderstanding:
    if not isinstance(record, Mapping):
        raise ValueError("understanding record criterion summary must be an object.")
    return CriterionUnderstanding(
        criterion_id=_record_str(record, "criterion_id"),
        criterion_description=_record_str(record, "criterion_description"),
        criterion_kind=_record_str(record, "criterion_kind"),
        required=_record_bool(record, "required"),
        blocking=_record_bool(record, "blocking"),
        alternative_group=_record_str(record, "alternative_group"),
        sufficiency_state=SufficiencyState(
            _record_str(record, "sufficiency_state")
        ),
        candidate_ids=_record_str_list(record, "candidate_ids"),
        binding_ids=_record_str_list(record, "binding_ids"),
        supporting_candidate_ids=_record_str_list(
            record, "supporting_candidate_ids"
        ),
        contradicting_candidate_ids=_record_str_list(
            record, "contradicting_candidate_ids"
        ),
        stale_candidate_ids=_record_str_list(record, "stale_candidate_ids"),
        missing_evidence=_record_str_list(record, "missing_evidence"),
        summary=_record_str(record, "summary"),
        unresolved_reason=_record_str(record, "unresolved_reason"),
    )


def _retrieval_summary_to_record(
    summary: RetrievalUnderstanding,
) -> dict[str, object]:
    return {
        "plan_id": summary.plan_id,
        "run_id": summary.run_id,
        "planned_step_count": summary.planned_step_count,
        "executed_step_count": summary.executed_step_count,
        "empty_step_count": summary.empty_step_count,
        "failed_step_count": summary.failed_step_count,
        "candidate_count": summary.candidate_count,
        "binding_count": summary.binding_count,
        "modes_used": list(summary.modes_used),
        "failed_step_ids": list(summary.failed_step_ids),
        "empty_step_ids": list(summary.empty_step_ids),
    }


def _retrieval_summary_from_record(record: object) -> RetrievalUnderstanding:
    if not isinstance(record, Mapping):
        raise ValueError("understanding record retrieval summary must be an object.")
    return RetrievalUnderstanding(
        plan_id=_record_str(record, "plan_id"),
        run_id=_record_str(record, "run_id"),
        planned_step_count=_record_int(record, "planned_step_count"),
        executed_step_count=_record_int(record, "executed_step_count"),
        empty_step_count=_record_int(record, "empty_step_count"),
        failed_step_count=_record_int(record, "failed_step_count"),
        candidate_count=_record_int(record, "candidate_count"),
        binding_count=_record_int(record, "binding_count"),
        modes_used=_record_str_list(record, "modes_used"),
        failed_step_ids=_record_str_list(record, "failed_step_ids"),
        empty_step_ids=_record_str_list(record, "empty_step_ids"),
    )


def _evidence_summary_to_record(
    summary: EvidenceUnderstanding,
) -> dict[str, object]:
    return {
        "candidate_id": summary.candidate_id,
        "step_id": summary.step_id,
        "criterion_ids": list(summary.criterion_ids),
        "retrieval_mode": summary.retrieval_mode,
        "evidence_kind": summary.evidence_kind,
        "source_reference": summary.source_reference,
        "sufficiency_role": summary.sufficiency_role,
        "summary": summary.summary,
    }


def _evidence_summary_from_record(record: object) -> EvidenceUnderstanding:
    if not isinstance(record, Mapping):
        raise ValueError("understanding record evidence summary must be an object.")
    return EvidenceUnderstanding(
        candidate_id=_record_str(record, "candidate_id"),
        step_id=_record_str(record, "step_id"),
        criterion_ids=_record_str_list(record, "criterion_ids"),
        retrieval_mode=_record_str(record, "retrieval_mode"),
        evidence_kind=_record_str(record, "evidence_kind"),
        source_reference=_record_str(record, "source_reference"),
        sufficiency_role=_record_str(record, "sufficiency_role"),
        summary=_record_str(record, "summary"),
    )


def understanding_report_to_record(report: UnderstandingReport) -> dict[str, Any]:
    """Serialize an :class:`UnderstandingReport` into a deterministic record.

    The whole inspectable report: every criterion's own outcome (including
    unresolved reasons and missing evidence), the retrieval summary, the
    evidence summaries, the aggregate gaps, and the next action — so a
    rebuild preserves the partial picture exactly as ERIE recorded it.
    """
    if not isinstance(report, UnderstandingReport):
        raise ValueError(
            "understanding_report_to_record requires an UnderstandingReport."
        )
    metadata = deepcopy(report.metadata)
    return {
        "report_id": report.report_id,
        "target_id": report.target_id,
        "target_description": report.target_description,
        "target_state": report.target_state.value,
        "plan_id": report.plan_id,
        "run_id": report.run_id,
        "sufficiency_report_id": report.sufficiency_report_id,
        "criterion_summaries": [
            _criterion_summary_to_record(summary)
            for summary in report.criterion_summaries
        ],
        "retrieval_summary": _retrieval_summary_to_record(
            report.retrieval_summary
        ),
        "evidence_summaries": [
            _evidence_summary_to_record(summary)
            for summary in report.evidence_summaries
        ],
        "unresolved_gaps": list(report.unresolved_gaps),
        "contradictions": list(report.contradictions),
        "stale_evidence": list(report.stale_evidence),
        "ambiguities": list(report.ambiguities),
        "missing_discriminators": list(report.missing_discriminators),
        "next_action": report.next_action.value,
        "reason": report.reason,
        "metadata": metadata,
    }


def understanding_report_from_record(
    record: Mapping[str, object],
) -> UnderstandingReport:
    """Rebuild an :class:`UnderstandingReport` from a persisted record.

    Read back exactly as recorded: per-criterion states, supporting ids,
    unresolved reasons, aggregate gaps, and the next action are restored
    verbatim — never recomputed from targets, runs, or sufficiency reports.
    """
    if not isinstance(record, Mapping):
        raise ValueError("an understanding record must be an object.")
    criteria_raw = record.get("criterion_summaries")
    if not isinstance(criteria_raw, list):
        raise ValueError("understanding record criterion_summaries must be a list.")
    evidence_raw = record.get("evidence_summaries")
    if not isinstance(evidence_raw, list):
        raise ValueError("understanding record evidence_summaries must be a list.")
    retrieval_raw = record.get("retrieval_summary")
    if not isinstance(retrieval_raw, Mapping):
        raise ValueError("understanding record retrieval_summary must be an object.")
    metadata_raw = record.get("metadata")
    if not isinstance(metadata_raw, dict):
        raise ValueError("understanding record metadata must be an object.")
    return UnderstandingReport(
        report_id=_record_str(record, "report_id"),
        target_id=_record_str(record, "target_id"),
        target_description=_record_str(record, "target_description"),
        target_state=TargetState(_record_str(record, "target_state")),
        plan_id=_record_str(record, "plan_id"),
        run_id=_record_str(record, "run_id"),
        sufficiency_report_id=_record_str(record, "sufficiency_report_id"),
        criterion_summaries=tuple(
            _criterion_summary_from_record(item) for item in criteria_raw
        ),
        retrieval_summary=_retrieval_summary_from_record(retrieval_raw),
        evidence_summaries=tuple(
            _evidence_summary_from_record(item) for item in evidence_raw
        ),
        unresolved_gaps=_record_str_list(record, "unresolved_gaps"),
        contradictions=_record_str_list(record, "contradictions"),
        stale_evidence=_record_str_list(record, "stale_evidence"),
        ambiguities=_record_str_list(record, "ambiguities"),
        missing_discriminators=_record_str_list(
            record, "missing_discriminators"
        ),
        next_action=UnderstandingNextAction(_record_str(record, "next_action")),
        reason=_record_str(record, "reason"),
        metadata=deepcopy(metadata_raw),
    )
