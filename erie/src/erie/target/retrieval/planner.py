"""Target-directed retrieval planning — criterion-driven evidence needs.

``plan_retrieval(target)`` is the deterministic bridge from an Active Target's
unsatisfied Satisfaction Criteria to a :class:`RetrievalPlan`.  It does *not*
retrieve, rank, or invoke any model.  Each plan step is justified by one or more
unsatisfied criteria and can explain why it exists.

Mapping summary:

    CriterionKind  ->  RetrievalMode  ->  expected evidence kind
    IDENTITY       ->  entity         ->  identity
    TEMPORAL       ->  temporal       ->  temporal
    CONSISTENCY    ->  contradiction  ->  contradiction
    EVIDENCE       ->  event          ->  evidence
    COMPLETENESS   ->  semantic       ->  corroboration
    CONSTRAINT     ->  exact          ->  constraint
    UNSPECIFIED    ->  semantic       ->  evidence

Priority:

    3 — blocking criterion (forces escalation)
    2 — required with weight >= 5
    1 — required with weight < 5
    0 — optional criterion

Alternative groups are handled group-awarely: if any member of an alternative
group is already satisfied, the remaining members are not planned.
"""

from __future__ import annotations

from erie.target.exceptions import TargetCompositionError
from erie.target.models import (
    ActiveTarget,
    CriterionEvaluation,
    CriterionKind,
    CriterionStatus,
    SatisfactionCriterion,
    TargetLifecycle,
)
from erie.target.retrieval.identity import (
    canonical_need_id,
    canonical_plan_id,
    canonical_step_id,
)
from erie.target.retrieval.models import (
    CriterionCoverage,
    PlanState,
    RetrievalMode,
    RetrievalNeed,
    RetrievalPlan,
    RetrievalStep,
)

__all__ = [
    "plan_retrieval",
    "PRIORITY_BLOCKING",
    "PRIORITY_HIGH",
    "PRIORITY_MEDIUM",
    "PRIORITY_LOW",
]

PRIORITY_BLOCKING = 3
PRIORITY_HIGH = 2
PRIORITY_MEDIUM = 1
PRIORITY_LOW = 0

_MODE_MAP: dict[CriterionKind, RetrievalMode] = {
    CriterionKind.IDENTITY: RetrievalMode.ENTITY,
    CriterionKind.TEMPORAL: RetrievalMode.TEMPORAL,
    CriterionKind.CONSISTENCY: RetrievalMode.CONTRADICTION,
    CriterionKind.EVIDENCE: RetrievalMode.EVENT,
    CriterionKind.COMPLETENESS: RetrievalMode.SEMANTIC,
    CriterionKind.CONSTRAINT: RetrievalMode.EXACT,
    CriterionKind.UNSPECIFIED: RetrievalMode.SEMANTIC,
}

_EVIDENCE_KIND_MAP: dict[CriterionKind, str] = {
    CriterionKind.IDENTITY: "identity",
    CriterionKind.TEMPORAL: "temporal",
    CriterionKind.CONSISTENCY: "contradiction",
    CriterionKind.EVIDENCE: "evidence",
    CriterionKind.COMPLETENESS: "corroboration",
    CriterionKind.CONSTRAINT: "constraint",
    CriterionKind.UNSPECIFIED: "evidence",
}

_REASON_TEMPLATE = (
    "Criterion '{description}' (kind={kind}, blocking={blocking}) "
    "remains {status}; retrieval mode '{mode}' for '{evidence_kind}' evidence."
)


def _mode_for_kind(kind: CriterionKind) -> RetrievalMode:
    return _MODE_MAP.get(kind, RetrievalMode.SEMANTIC)


def _evidence_kind_for(kind: CriterionKind) -> str:
    return _EVIDENCE_KIND_MAP.get(kind, "evidence")


def _priority_for(criterion: SatisfactionCriterion) -> int:
    if criterion.blocking:
        return PRIORITY_BLOCKING
    if criterion.required:
        if criterion.weight >= 5:
            return PRIORITY_HIGH
        return PRIORITY_MEDIUM
    return PRIORITY_LOW


def _evaluation_for(
    criterion_id: str,
    evaluations: tuple[CriterionEvaluation, ...],
) -> CriterionEvaluation | None:
    for ev in evaluations:
        if ev.criterion_id == criterion_id:
            return ev
    return None


def _status_of(
    target: ActiveTarget,
    criterion: SatisfactionCriterion,
) -> CriterionStatus:
    ev = _evaluation_for(criterion.criterion_id, target.evaluations)
    if ev is not None:
        return ev.status
    return CriterionStatus.UNSATISFIED


def _is_group_satisfied(
    target: ActiveTarget,
    criterion: SatisfactionCriterion,
) -> bool:
    """True if any member of the same alternative group is satisfied."""
    if not criterion.alternative_group:
        return False
    for other in target.criteria:
        if other.alternative_group == criterion.alternative_group:
            if _status_of(target, other) == CriterionStatus.SATISFIED:
                return True
    return False


def _unsatisfied_criteria(target: ActiveTarget) -> list[SatisfactionCriterion]:
    """Criteria that need further retrieval, respecting alternative groups.

    - SATISFIED criteria are skipped.
    - EXHAUSTED criteria are skipped (no evidence remains to retrieve).
    - AMBIGUOUS criteria produce a contradiction-mode step.
    - If an alternative group has a satisfied member, all other members
      in that group are skipped.
    - UNSATISFIED criteria produce steps based on their kind.
    """
    result: list[SatisfactionCriterion] = []
    for criterion in target.criteria:
        status = _status_of(target, criterion)
        if status == CriterionStatus.SATISFIED:
            continue
        if status == CriterionStatus.EXHAUSTED:
            continue
        if _is_group_satisfied(target, criterion):
            continue
        result.append(criterion)
    return result


def _query_terms_for(
    criterion: SatisfactionCriterion,
    target: ActiveTarget,
) -> tuple[str, ...]:
    """Derive query terms from the criterion's missing_evidence, if available.

    Falls back to tokens from the criterion description when no evaluation
    provides explicit missing-evidence references.
    """
    ev = _evaluation_for(criterion.criterion_id, target.evaluations)
    if ev is not None and ev.missing_evidence:
        return ev.missing_evidence
    tokens = tuple(
        token
        for token in criterion.description.split()
        if len(token) > 2 and token.isalpha()
    )
    return tokens


def _need_for(
    target: ActiveTarget,
    criterion: SatisfactionCriterion,
) -> RetrievalNeed:
    mode = _mode_for_kind(criterion.kind)
    evidence_kind = _evidence_kind_for(criterion.kind)
    status = _status_of(target, criterion)
    priority = _priority_for(criterion)
    query_terms = _query_terms_for(criterion, target)
    if status == CriterionStatus.AMBIGUOUS:
        mode = RetrievalMode.CONTRADICTION
        evidence_kind = "contradiction"
    reason = _REASON_TEMPLATE.format(
        description=criterion.description,
        kind=criterion.kind.value,
        blocking=criterion.blocking,
        status=status.value,
        mode=mode.value,
        evidence_kind=evidence_kind,
    )
    need_id = canonical_need_id(
        (criterion.criterion_id,),
        mode.value,
    )
    return RetrievalNeed(
        need_id=need_id,
        criterion_ids=(criterion.criterion_id,),
        mode=mode,
        query_terms=query_terms,
        expected_evidence_kind=evidence_kind,
        evidence_description=criterion.description,
        priority=priority,
        reason=reason,
    )


def _coverage_for(
    target: ActiveTarget,
    criterion: SatisfactionCriterion,
) -> CriterionCoverage:
    ev = _evaluation_for(criterion.criterion_id, target.evaluations)
    satisfied_by = tuple(
        ref for ref in (ev.evidence_references if ev else ())
    )
    expected = (_evidence_kind_for(criterion.kind),)
    status = _status_of(target, criterion)
    if status == CriterionStatus.AMBIGUOUS:
        expected = ("contradiction",)
    return CriterionCoverage(
        criterion_id=criterion.criterion_id,
        criterion_description=criterion.description,
        criterion_kind=criterion.kind.value,
        expected_evidence_kinds=expected,
        satisfied_by=satisfied_by,
    )


def plan_retrieval(target: ActiveTarget) -> RetrievalPlan:
    """Produce a deterministic retrieval plan from an Active Target.

    Returns an empty plan (state=COMPLETE) when all required criteria are
    satisfied.  Returns a plan with one step per unsatisfied criterion
    (respecting alternative groups) when work remains (state=PENDING).
    """
    if target is None:
        raise TargetCompositionError("Cannot plan retrieval for None.")

    plan_id = canonical_plan_id(target.target_id)

    coverage = tuple(
        _coverage_for(target, criterion) for criterion in target.criteria
    )

    all_required = set(
        criterion.criterion_id
        for criterion in target.criteria
        if criterion.required
    )
    satisfied_required = set(
        criterion.criterion_id
        for criterion in target.criteria
        if criterion.required
        and _status_of(target, criterion) == CriterionStatus.SATISFIED
    )

    if target.lifecycle in (
        TargetLifecycle.SATISFIED,
        TargetLifecycle.ABANDONED,
        TargetLifecycle.ARCHIVED,
    ):
        return RetrievalPlan(
            plan_id=plan_id,
            target_id=target.target_id,
            state=PlanState.COMPLETE,
            steps=(),
            coverage=coverage,
        )

    if not target.criteria:
        return RetrievalPlan(
            plan_id=plan_id,
            target_id=target.target_id,
            state=PlanState.EMPTY,
            steps=(),
            coverage=coverage,
        )

    if all_required and all_required == satisfied_required:
        return RetrievalPlan(
            plan_id=plan_id,
            target_id=target.target_id,
            state=PlanState.COMPLETE,
            steps=(),
            coverage=coverage,
        )

    unsatisfied = _unsatisfied_criteria(target)

    if not unsatisfied:
        return RetrievalPlan(
            plan_id=plan_id,
            target_id=target.target_id,
            state=PlanState.COMPLETE,
            steps=(),
            coverage=coverage,
        )

    needs = [_need_for(target, criterion) for criterion in unsatisfied]
    steps = tuple(
        RetrievalStep(
            step_id=canonical_step_id(need.need_id),
            target_id=target.target_id,
            plan_id=plan_id,
            need_id=need.need_id,
            criterion_ids=need.criterion_ids,
            mode=need.mode,
            query_terms=need.query_terms,
            expected_evidence_kind=need.expected_evidence_kind,
            priority=need.priority,
            reason=need.reason,
            evidence_description=need.evidence_description,
        )
        for need in needs
    )

    return RetrievalPlan(
        plan_id=plan_id,
        target_id=target.target_id,
        state=PlanState.PENDING,
        steps=steps,
        coverage=coverage,
    )
