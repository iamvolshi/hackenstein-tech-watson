"""Evidence sufficiency evaluation — criterion-level evidence assessment.

``evaluate_evidence_sufficiency`` consumes a :class:`RetrievalPlan`,
:class:`RetrievalRun`, and :class:`EvidenceBinding` set to produce a
:class:`SufficiencyReport`.  It determines, for each satisfaction criterion,
whether the bound evidence is sufficient, contradictory, stale, ambiguous,
or missing a discriminator.

This module does not retrieve, rank, or invoke any model.  It does not
mutate the target, plan, or run.  It does not answer the investigation.

Metadata keys recognized on :class:`EvidenceCandidate`:

    ``contradicts``    — True: candidate explicitly contradicts the claim.
    ``stale``          — True: candidate is outdated or no longer current.
    ``ambiguous``      — True: candidate is ambiguous / inconclusive.
    ``disambiguated``  — True: candidate provides a discriminator that
                          distinguishes between alternatives.
    ``asserts``       — a non-empty claim string (or non-empty sequence
                          of claim strings) the provider asserts this
                          candidate establishes about the step's
                          proposition.

Support contract (OCME 032): positive support is asserted, never inferred
from retrieval success.  A candidate counts as supporting a criterion only
when the provider explicitly declares an assertion about the step's
proposition (``asserts``) and the candidate carries the expected evidence
kind.  Merely matching the expected evidence kind is not support — the
universal adapter behavior is to stamp ``evidence_kind`` with the step's
expectation, so a kind check alone is satisfied by every candidate a
step returns.  Candidates that do not assert the proposition are never
promoted: they remain bound and retrieved (inspectable research material)
while the criterion stays INSUFFICIENT with an explicit reason.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.target.models import (
    ActiveTarget,
    CriterionKind,
    CriterionStatus,
    SatisfactionCriterion,
)
from erie.target.retrieval.binding import EvidenceBinding
from erie.target.retrieval.execution import (
    EvidenceCandidate,
    RetrievalRun,
    StepResultState,
)
from erie.target.retrieval.identity import (
    canonical_report_id,
    canonical_sufficiency_id,
)
from erie.target.retrieval.models import RetrievalPlan
from erie.target.retrieval.semantics import (
    SufficiencyState,
    criterion_effectively_satisfied,
    required_or_blocking,
    required_temporal,
)

__all__ = [
    "CriterionSufficiency",
    "SufficiencyOverallState",
    "SufficiencyReport",
    "SufficiencyState",
    "evaluate_evidence_sufficiency",
]


class SufficiencyOverallState(StrEnum):
    """Report-level evaluation result."""

    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    CONTRADICTORY = "contradictory"
    STALE = "stale"
    AMBIGUOUS = "ambiguous"
    EMPTY = "empty"


# Metadata keys recognized on EvidenceCandidate
_CONTRADICTS_KEY = "contradicts"
_STALE_KEY = "stale"
_AMBIGUOUS_KEY = "ambiguous"
_DISAMBIGUATED_KEY = "disambiguated"
_ASSERTS_KEY = "asserts"


def _declared_assertions(candidate: EvidenceCandidate) -> tuple[str, ...]:
    """The proposition claims a provider explicitly asserts for this candidate.

    Reads the documented ``asserts`` metadata key: either a non-empty
    string or a non-empty sequence of non-empty strings.  Any other value
    is treated as absent — metadata is provider-owned, so a malformed
    shape is not evidence of support.  This fails closed: without a
    declaration the candidate can never become supporting evidence.
    """
    value = candidate.metadata.get(_ASSERTS_KEY)
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, (list, tuple)):
        return tuple(
            item
            for item in value
            if isinstance(item, str) and item.strip()
        )
    return ()


@dataclass(frozen=True)
class CriterionSufficiency:
    """Deterministic evaluation for one satisfaction criterion.

    Explains why a criterion is or is not sufficiently supported by the
    bound evidence candidates.
    """

    sufficiency_id: str
    target_id: str
    plan_id: str
    run_id: str
    criterion_id: str
    criterion_description: str
    criterion_kind: str
    state: SufficiencyState
    candidate_ids: tuple[str, ...]
    binding_ids: tuple[str, ...]
    supporting_candidate_ids: tuple[str, ...]
    contradicting_candidate_ids: tuple[str, ...]
    stale_candidate_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class SufficiencyReport:
    """Deterministic sufficiency report for a target's retrieval result.

    Does not mutate the target.  Serves as input to answer generation,
    Scratch, Piggyback Seed construction, or target re-evaluation.
    """

    report_id: str
    target_id: str
    plan_id: str
    run_id: str
    criterion_evaluations: tuple[CriterionSufficiency, ...]
    overall_state: SufficiencyOverallState
    satisfied_criterion_ids: tuple[str, ...]
    contradicted_criterion_ids: tuple[str, ...]
    stale_criterion_ids: tuple[str, ...]
    ambiguous_criterion_ids: tuple[str, ...]
    missing_discriminator_criterion_ids: tuple[str, ...]
    metadata: dict[str, Any] = field(default_factory=dict)


def _criterion_status(
    target: ActiveTarget,
    criterion_id: str,
) -> CriterionStatus:
    """Look up the deterministic status of a criterion from the target."""
    for eval in target.evaluations:
        if eval.criterion_id == criterion_id:
            return eval.status
    return CriterionStatus.UNSATISFIED


def _expected_evidence_kind(
    plan: RetrievalPlan,
    criterion_id: str,
) -> str | None:
    """Look up the expected evidence kind for a criterion from plan coverage."""
    for coverage in plan.coverage:
        if coverage.criterion_id == criterion_id:
            if coverage.expected_evidence_kinds:
                return coverage.expected_evidence_kinds[0]
    return None


def _candidate_lookup(
    run: RetrievalRun,
) -> dict[str, EvidenceCandidate]:
    """Build a candidate_id -> EvidenceCandidate map from the run."""
    result: dict[str, EvidenceCandidate] = {}
    for step_result in run.step_results:
        if step_result.state != StepResultState.COMPLETE:
            continue
        for candidate in step_result.candidates:
            result[candidate.candidate_id] = candidate
    return result


def _evaluate_criterion(
    target: ActiveTarget,
    plan: RetrievalPlan,
    run: RetrievalRun,
    criterion: SatisfactionCriterion,
    criterion_bindings: tuple[EvidenceBinding, ...],
    candidate_lookup: dict[str, EvidenceCandidate],
) -> CriterionSufficiency:
    """Evaluate sufficiency for a single criterion."""
    target_status = _criterion_status(target, criterion.criterion_id)
    if target_status == CriterionStatus.SATISFIED:
        return CriterionSufficiency(
            sufficiency_id=canonical_sufficiency_id(
                criterion.criterion_id,
                SufficiencyState.SUFFICIENT,
                (),
            ),
            target_id=criterion.target_id,
            plan_id=plan.plan_id,
            run_id=run.run_id,
            criterion_id=criterion.criterion_id,
            criterion_description=criterion.description,
            criterion_kind=criterion.kind.value,
            state=SufficiencyState.SUFFICIENT,
            candidate_ids=(),
            binding_ids=(),
            supporting_candidate_ids=(),
            contradicting_candidate_ids=(),
            stale_candidate_ids=(),
            missing_evidence=(),
            reason="Criterion is already satisfied in target evaluations.",
        )

    binding_ids = tuple(b.binding_id for b in criterion_bindings)
    candidate_ids = tuple(
        b.candidate_id for b in criterion_bindings
    )

    # Resolve candidates from bindings
    candidates = tuple(
        candidate_lookup[b.candidate_id]
        for b in criterion_bindings
        if b.candidate_id in candidate_lookup
    )

    if not candidates:
        missing = _missing_evidence_for(target, criterion)
        return CriterionSufficiency(
            sufficiency_id=canonical_sufficiency_id(
                criterion.criterion_id,
                SufficiencyState.INSUFFICIENT,
                candidate_ids,
            ),
            target_id=criterion.target_id,
            plan_id=plan.plan_id,
            run_id=run.run_id,
            criterion_id=criterion.criterion_id,
            criterion_description=criterion.description,
            criterion_kind=criterion.kind.value,
            state=SufficiencyState.INSUFFICIENT,
            candidate_ids=candidate_ids,
            binding_ids=binding_ids,
            supporting_candidate_ids=(),
            contradicting_candidate_ids=(),
            stale_candidate_ids=(),
            missing_evidence=missing,
            reason=(
                f"No evidence candidates bound to this criterion. "
                f"Missing: {', '.join(missing) if missing else 'unknown'}."
            ),
        )

    # Positive support requires a provider declaration and expected kind in
    # every state, including early-return contradiction/discriminator cases.
    expected_kind = _expected_evidence_kind(plan, criterion.criterion_id)
    asserting = tuple(
        c for c in candidates
        if _declared_assertions(c)
        and (expected_kind is None or c.evidence_kind == expected_kind)
    )

    # Check for contradiction (dominates)
    contradicting = tuple(
        c for c in candidates if c.metadata.get(_CONTRADICTS_KEY) is True
    )
    if contradicting:
        return CriterionSufficiency(
            sufficiency_id=canonical_sufficiency_id(
                criterion.criterion_id,
                SufficiencyState.CONTRADICTORY,
                candidate_ids,
            ),
            target_id=criterion.target_id,
            plan_id=plan.plan_id,
            run_id=run.run_id,
            criterion_id=criterion.criterion_id,
            criterion_description=criterion.description,
            criterion_kind=criterion.kind.value,
            state=SufficiencyState.CONTRADICTORY,
            candidate_ids=candidate_ids,
            binding_ids=binding_ids,
            supporting_candidate_ids=tuple(
                c.candidate_id for c in asserting
                if c.metadata.get(_CONTRADICTS_KEY) is not True
            ),
            contradicting_candidate_ids=tuple(
                c.candidate_id for c in contradicting
            ),
            stale_candidate_ids=(),
            missing_evidence=(),
            reason=(
                f"Contradictory evidence found: "
                f"{len(contradicting)} candidate(s) explicitly indicate contradiction."
            ),
        )

    # Check for staleness (temporal/currentness criteria)
    if criterion.kind == CriterionKind.TEMPORAL:
        stale = tuple(
            c for c in candidates if c.metadata.get(_STALE_KEY) is True
        )
        if stale:
            return CriterionSufficiency(
                sufficiency_id=canonical_sufficiency_id(
                    criterion.criterion_id,
                    SufficiencyState.STALE,
                    candidate_ids,
                ),
                target_id=criterion.target_id,
                plan_id=plan.plan_id,
                run_id=run.run_id,
                criterion_id=criterion.criterion_id,
                criterion_description=criterion.description,
                criterion_kind=criterion.kind.value,
                state=SufficiencyState.STALE,
                candidate_ids=candidate_ids,
                binding_ids=binding_ids,
                supporting_candidate_ids=(),
                contradicting_candidate_ids=(),
                stale_candidate_ids=tuple(
                    c.candidate_id for c in stale
                ),
                missing_evidence=(),
                reason=(
                    f"Stale evidence found: {len(stale)} candidate(s) "
                    f"are marked as not current."
                ),
            )

    # Check for ambiguity
    ambiguous = tuple(
        c for c in candidates if c.metadata.get(_AMBIGUOUS_KEY) is True
    )
    if ambiguous:
        return CriterionSufficiency(
            sufficiency_id=canonical_sufficiency_id(
                criterion.criterion_id,
                SufficiencyState.AMBIGUOUS,
                candidate_ids,
            ),
            target_id=criterion.target_id,
            plan_id=plan.plan_id,
            run_id=run.run_id,
            criterion_id=criterion.criterion_id,
            criterion_description=criterion.description,
            criterion_kind=criterion.kind.value,
            state=SufficiencyState.AMBIGUOUS,
            candidate_ids=candidate_ids,
            binding_ids=binding_ids,
            supporting_candidate_ids=(),
            contradicting_candidate_ids=(),
            stale_candidate_ids=(),
            missing_evidence=(),
            reason=(
                f"Ambiguous evidence: {len(ambiguous)} candidate(s) "
                f"are marked ambiguous."
            ),
        )

    # Check for missing discriminator (identity criteria)
    needs_discriminator = (
        criterion.kind == CriterionKind.IDENTITY
        or bool(criterion.alternative_group)
    )
    if needs_discriminator:
        disambiguated = tuple(
            c for c in candidates if c.metadata.get(_DISAMBIGUATED_KEY) is True
        )
        if not disambiguated:
            missing = _missing_evidence_for(target, criterion)
            return CriterionSufficiency(
                sufficiency_id=canonical_sufficiency_id(
                    criterion.criterion_id,
                    SufficiencyState.MISSING_DISCRIMINATOR,
                    candidate_ids,
                ),
                target_id=criterion.target_id,
                plan_id=plan.plan_id,
                run_id=run.run_id,
                criterion_id=criterion.criterion_id,
                criterion_description=criterion.description,
                criterion_kind=criterion.kind.value,
                state=SufficiencyState.MISSING_DISCRIMINATOR,
                candidate_ids=candidate_ids,
                binding_ids=binding_ids,
                supporting_candidate_ids=tuple(
                    c.candidate_id for c in asserting
                ),
                contradicting_candidate_ids=(),
                stale_candidate_ids=(),
                missing_evidence=missing,
                reason=(
                    "Evidence exists but none provides a discriminator "
                    "to distinguish between alternatives."
                ),
            )

    # Positive support: an explicit provider assertion about the step's
    # proposition, carried by a candidate of the expected evidence kind.
    # Matching the expected kind alone is never support (OCME 032) — the
    # kind check is tautological for adapters that echo the step's own
    # expectation, so it would promote every retrieved candidate.
    supporting = asserting
    if supporting:
        return CriterionSufficiency(
            sufficiency_id=canonical_sufficiency_id(
                criterion.criterion_id,
                SufficiencyState.SUFFICIENT,
                candidate_ids,
            ),
            target_id=criterion.target_id,
            plan_id=plan.plan_id,
            run_id=run.run_id,
            criterion_id=criterion.criterion_id,
            criterion_description=criterion.description,
            criterion_kind=criterion.kind.value,
            state=SufficiencyState.SUFFICIENT,
            candidate_ids=candidate_ids,
            binding_ids=binding_ids,
            supporting_candidate_ids=tuple(
                c.candidate_id for c in supporting
            ),
            contradicting_candidate_ids=(),
            stale_candidate_ids=(),
            missing_evidence=(),
            reason=(
                f"Supported by {len(supporting)} candidate(s) asserting "
                f"the required proposition."
            ),
        )

    return CriterionSufficiency(
        sufficiency_id=canonical_sufficiency_id(
            criterion.criterion_id,
            SufficiencyState.INSUFFICIENT,
            candidate_ids,
        ),
        target_id=criterion.target_id,
        plan_id=plan.plan_id,
        run_id=run.run_id,
        criterion_id=criterion.criterion_id,
        criterion_description=criterion.description,
        criterion_kind=criterion.kind.value,
        state=SufficiencyState.INSUFFICIENT,
        candidate_ids=candidate_ids,
        binding_ids=binding_ids,
        supporting_candidate_ids=(),
        contradicting_candidate_ids=(),
        stale_candidate_ids=(),
        missing_evidence=(),
        reason=(
            "Evidence candidates found but none asserts the required "
            "proposition (provider metadata key 'asserts' is absent or "
            "empty) with the expected evidence kind."
        ),
    )


def _missing_evidence_for(
    target: ActiveTarget,
    criterion: SatisfactionCriterion,
) -> tuple[str, ...]:
    """Extract missing_evidence from the criterion's target evaluation."""
    for eval in target.evaluations:
        if eval.criterion_id == criterion.criterion_id:
            return eval.missing_evidence
    return ()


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


def _derive_overall_state(
    evaluations: tuple[CriterionSufficiency, ...],
    target: ActiveTarget,
) -> SufficiencyOverallState:
    """Derive the report-level state from criterion-level evaluations.

    Priority order:
    1. CONTRADICTORY — any required/blocking criterion is contradictory.
    2. STALE — any required temporal criterion is stale.
    3. AMBIGUOUS — any required criterion is ambiguous.
    4. INCOMPLETE — any required criterion is insufficient/missing_discriminator.
    5. COMPLETE — all required criteria/groups are sufficient.
    6. EMPTY — no criteria.

    Optional-only: complete only when all optional criteria/groups are sufficient.
    """
    if not target.criteria:
        return SufficiencyOverallState.EMPTY

    eval_by_cid = {ev.criterion_id: ev for ev in evaluations}
    state_by_id = {cid: ev.state for cid, ev in eval_by_cid.items()}
    group_members = _group_member_ids(target)

    # Priority 1: Contradictory required/blocking
    for criterion in target.criteria:
        if not required_or_blocking(criterion.required, criterion.blocking):
            continue
        if criterion_effectively_satisfied(
            criterion.criterion_id,
            criterion.alternative_group,
            state_by_id,
            group_members.get(criterion.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(criterion.criterion_id)
        if ev and ev.state == SufficiencyState.CONTRADICTORY:
            return SufficiencyOverallState.CONTRADICTORY

    # Priority 2: Stale required temporal
    for criterion in target.criteria:
        if not required_temporal(
            criterion.required, criterion.kind.value
        ):
            continue
        if criterion_effectively_satisfied(
            criterion.criterion_id,
            criterion.alternative_group,
            state_by_id,
            group_members.get(criterion.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(criterion.criterion_id)
        if ev and ev.state == SufficiencyState.STALE:
            return SufficiencyOverallState.STALE

    # Priority 3: Ambiguous required
    for criterion in target.criteria:
        if not criterion.required:
            continue
        if criterion_effectively_satisfied(
            criterion.criterion_id,
            criterion.alternative_group,
            state_by_id,
            group_members.get(criterion.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(criterion.criterion_id)
        if ev and ev.state == SufficiencyState.AMBIGUOUS:
            return SufficiencyOverallState.AMBIGUOUS

    # Priority 4: Insufficient / missing discriminator for required
    for criterion in target.criteria:
        if not criterion.required:
            continue
        if criterion_effectively_satisfied(
            criterion.criterion_id,
            criterion.alternative_group,
            state_by_id,
            group_members.get(criterion.alternative_group, ()),
        ):
            continue
        ev = eval_by_cid.get(criterion.criterion_id)
        if ev and ev.state in (
            SufficiencyState.INSUFFICIENT,
            SufficiencyState.MISSING_DISCRIMINATOR,
        ):
            return SufficiencyOverallState.INCOMPLETE

    # Priority 5: All required criteria/groups sufficient (or no required criteria)
    required_criteria = tuple(c for c in target.criteria if c.required)
    if required_criteria:
        all_required_sufficient = all(
            criterion_effectively_satisfied(
                c.criterion_id,
                c.alternative_group,
                state_by_id,
                group_members.get(c.alternative_group, ()),
            )
            for c in required_criteria
        )
        if all_required_sufficient:
            return SufficiencyOverallState.COMPLETE
        return SufficiencyOverallState.INCOMPLETE

    # Optional-only: complete only if all optional criteria/groups are sufficient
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
        return SufficiencyOverallState.COMPLETE
    return SufficiencyOverallState.INCOMPLETE


def evaluate_evidence_sufficiency(
    target: ActiveTarget,
    plan: RetrievalPlan,
    run: RetrievalRun,
    bindings: tuple[EvidenceBinding, ...],
) -> SufficiencyReport:
    """Evaluate whether bound evidence is sufficient to satisfy each criterion.

    Produces a :class:`SufficiencyReport` — one :class:`CriterionSufficiency`
    per criterion — without mutating the target, plan, or run.
    """
    if target is None:
        raise ValueError("Cannot evaluate sufficiency for None target.")
    if plan is None:
        raise ValueError("Cannot evaluate sufficiency for None plan.")
    if run is None:
        raise ValueError("Cannot evaluate sufficiency for None run.")

    # Group bindings by criterion_id
    bindings_by_criterion: dict[str, list[EvidenceBinding]] = {}
    for binding in bindings:
        bindings_by_criterion.setdefault(
            binding.criterion_id, []
        ).append(binding)

    # Build candidate lookup from the run
    candidate_lookup = _candidate_lookup(run)

    # Evaluate each criterion
    evaluations: list[CriterionSufficiency] = []
    for criterion in target.criteria:
        criterion_bindings = tuple(
            bindings_by_criterion.get(criterion.criterion_id, [])
        )
        ev = _evaluate_criterion(
            target, plan, run, criterion, criterion_bindings, candidate_lookup
        )
        evaluations.append(ev)

    eval_tuple = tuple(evaluations)

    # Derive report-level state
    overall_state = _derive_overall_state(eval_tuple, target)

    # Aggregate per-state criterion ids
    satisfied = tuple(
        ev.criterion_id for ev in evaluations
        if ev.state == SufficiencyState.SUFFICIENT
    )
    contradicted = tuple(
        ev.criterion_id for ev in evaluations
        if ev.state == SufficiencyState.CONTRADICTORY
    )
    stale = tuple(
        ev.criterion_id for ev in evaluations
        if ev.state == SufficiencyState.STALE
    )
    ambiguous = tuple(
        ev.criterion_id for ev in evaluations
        if ev.state == SufficiencyState.AMBIGUOUS
    )
    missing_disc = tuple(
        ev.criterion_id for ev in evaluations
        if ev.state == SufficiencyState.MISSING_DISCRIMINATOR
    )

    report_id = canonical_report_id(plan.plan_id, run.run_id)

    return SufficiencyReport(
        report_id=report_id,
        target_id=plan.target_id,
        plan_id=plan.plan_id,
        run_id=run.run_id,
        criterion_evaluations=eval_tuple,
        overall_state=overall_state,
        satisfied_criterion_ids=satisfied,
        contradicted_criterion_ids=contradicted,
        stale_criterion_ids=stale,
        ambiguous_criterion_ids=ambiguous,
        missing_discriminator_criterion_ids=missing_disc,
    )
