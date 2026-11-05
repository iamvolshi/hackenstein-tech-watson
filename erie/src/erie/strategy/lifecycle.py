"""Strategy-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no execution, no LLMs.

The Strategy engine evaluates multiple valid plans (candidates), ranks them,
and selects a preferred strategy. It never builds plans and never executes
them. Ranking is deterministic: scores descending, ties broken by candidate id
ascending — reproducible from identical inputs.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.policy.models import PolicyDecision, PolicyResult
from erie.strategy.exceptions import (
    StrategyCompositionError,
    StrategyIdentityError,
    StrategySelectionError,
    StrategyValidationError,
)
from erie.strategy.identity import (
    canonical_strategy_id as _canonical_strategy_id,
)
from erie.strategy.identity import strategy_identity
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyIdentity,
    StrategyRankEntry,
    StrategyRanking,
    StrategyScore,
    StrategyScoreDimension,
    StrategySummary,
)
from erie.strategy.validation import (
    compute_summary,
    validate_strategy,
    validate_strategy_candidate,
    validate_strategy_decision,
    validate_strategy_evaluation,
    validate_strategy_identity,
    validate_strategy_ranking,
    validate_strategy_score,
    validate_strategy_summary,
)
from erie.workflow.models import WorkflowPhase

__all__ = [
    "select_strategy",
    "evaluate_candidates",
    "evaluate_candidate",
    "rank_candidates",
    "derive_summary",
    "create_identity",
    "validate",
]

_WORKFLOW_READINESS: dict[WorkflowPhase, float] = {
    WorkflowPhase.READY: 1.0,
    WorkflowPhase.COMPLETED: 1.0,
    WorkflowPhase.EXECUTING: 0.9,
    WorkflowPhase.PLANNED: 0.6,
    WorkflowPhase.PAUSED: 0.5,
    WorkflowPhase.FAILED: 0.0,
    WorkflowPhase.CANCELLED: 0.0,
}

_POLICY_COMPLIANCE: dict[PolicyDecision, float] = {
    PolicyDecision.PASS: 1.0,
    PolicyDecision.WARNING: 0.6,
    PolicyDecision.FAIL: 0.0,
    PolicyDecision.NOT_APPLICABLE: 0.5,
}


def create_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic strategy_id for an investigation.

    Raises :class:`StrategyIdentityError` if the investigation id is missing.
    """
    if not investigation.investigation_id or not str(
        investigation.investigation_id
    ).strip():
        raise StrategyIdentityError(
            "Investigation id is required for strategy identity."
        )
    return _canonical_strategy_id(
        investigation.investigation_id, schema_version=schema_version
    )


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _candidate_plan_id(candidate: StrategyCandidate) -> str:
    return candidate.plan.plan_id


def evaluate_candidate(
    candidate: StrategyCandidate,
    *,
    policy: PolicyResult | None = None,
) -> StrategyEvaluation:
    """Evaluate a single candidate across all scoring dimensions.

    All dimension scores are floats in ``[0, 1]`` where higher is better.
    Deterministic from the candidate's references — no randomness.
    """
    if candidate is None:
        raise StrategyCompositionError("Cannot evaluate a None candidate.")

    plan = candidate.plan
    workflow = candidate.workflow
    assessment = candidate.assessment
    reasoning = candidate.reasoning

    # Confidence.
    if reasoning is not None and reasoning.overall_confidence is not None:
        confidence = round(reasoning.overall_confidence.level, 4)
        confidence_basis = ("reasoning_confidence",)
    elif assessment is not None:
        confidence = round(assessment.summary.confidence, 4)
        confidence_basis = ("assessment_confidence",)
    else:
        confidence = 0.5
        confidence_basis = ("no_confidence_input",)

    # Completeness: plan objectives coverage.
    completeness = round(
        min(1.0, plan.summary.objective_count / 3.0), 4
    )
    completeness_basis = (f"objective_count={plan.summary.objective_count}",)

    # Policy compliance.
    if policy is not None:
        policy_score = _POLICY_COMPLIANCE[policy.overall]
        policy_basis = (f"policy_overall={policy.overall.value}",)
    else:
        policy_score = 1.0
        policy_basis = ("no_policy_input",)

    # Assessment quality.
    if assessment is not None:
        assessment_quality = round(assessment.summary.overall_score, 4)
        assessment_basis = ("assessment_overall",)
    else:
        assessment_quality = 0.5
        assessment_basis = ("no_assessment_input",)

    # Dependency complexity (inverse: fewer dependencies is better).
    dependency_ratio = plan.summary.dependency_count / max(1, plan.summary.step_count)
    dependency_complexity = round(1.0 - min(1.0, dependency_ratio / 2.0), 4)
    dependency_basis = (
        f"dependency_count={plan.summary.dependency_count}",
        f"step_count={plan.summary.step_count}",
    )

    # Execution readiness.
    if workflow is not None:
        execution_readiness = _WORKFLOW_READINESS[workflow.phase]
        readiness_basis = (f"workflow_phase={workflow.phase.value}",)
    elif plan.summary.ordered:
        execution_readiness = 0.8
        readiness_basis = ("plan_ordered",)
    else:
        execution_readiness = 0.5
        readiness_basis = ("plan_unordered",)

    # Risk (inverse: fewer risks is better).
    risk_basis: tuple[str, ...]
    if assessment is not None:
        risk_count = len(assessment.risks)
        risk_basis = (f"risk_count={risk_count}",)
    elif reasoning is not None:
        risk_count = len(reasoning.conflicts) + len(reasoning.gaps)
        risk_basis = (
            f"conflicts={len(reasoning.conflicts)}",
            f"gaps={len(reasoning.gaps)}",
        )
    else:
        risk_count = 0
        risk_basis = ("no_risk_input",)
    risk_score = round(1.0 - min(1.0, risk_count / 4.0), 4)

    scores = (
        StrategyScore(
            dimension=StrategyScoreDimension.CONFIDENCE,
            value=confidence,
            basis=confidence_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.COMPLETENESS,
            value=completeness,
            basis=completeness_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.POLICY_COMPLIANCE,
            value=policy_score,
            basis=policy_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.ASSESSMENT_QUALITY,
            value=assessment_quality,
            basis=assessment_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.DEPENDENCY_COMPLEXITY,
            value=dependency_complexity,
            basis=dependency_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.EXECUTION_READINESS,
            value=execution_readiness,
            basis=readiness_basis,
        ),
        StrategyScore(
            dimension=StrategyScoreDimension.RISK,
            value=risk_score,
            basis=risk_basis,
        ),
    )

    overall = round(
        sum(score.value * score.weight for score in scores)
        / sum(score.weight for score in scores),
        4,
    )

    evaluation = StrategyEvaluation(
        candidate_id=candidate.candidate_id,
        plan_id=_candidate_plan_id(candidate),
        scores=scores,
        overall_score=overall,
        rationale=(
            f"Evaluated candidate {candidate.candidate_id} with overall score {overall:.4f}."
        ),
    )

    result = validate_strategy_evaluation(evaluation)
    if not result.valid:
        raise StrategyValidationError("; ".join(i.message for i in result.issues))
    return evaluation


def evaluate_candidates(
    candidates: tuple[StrategyCandidate, ...],
    *,
    policy_results: dict[str, PolicyResult] | None = None,
) -> tuple[StrategyEvaluation, ...]:
    """Evaluate every candidate independently.

    ``policy_results`` maps ``plan_id`` to a :class:`PolicyResult`.
    """
    if candidates is None:
        raise StrategyCompositionError("Cannot evaluate None candidates.")

    results: list[StrategyEvaluation] = []
    for candidate in candidates:
        policy = None
        if policy_results is not None:
            policy = policy_results.get(candidate.plan.plan_id)
        results.append(evaluate_candidate(candidate, policy=policy))

    return tuple(
        sorted(results, key=lambda e: (e.candidate_id))
    )


def rank_candidates(
    evaluations: tuple[StrategyEvaluation, ...],
) -> StrategyRanking:
    """Rank candidates deterministically by overall score.

    Scores sort descending; ties are broken by candidate id ascending.
    """
    if evaluations is None:
        raise StrategyCompositionError("Cannot rank None evaluations.")

    ordered = sorted(
        evaluations,
        key=lambda e: (-e.overall_score, e.candidate_id),
    )

    entries = tuple(
        StrategyRankEntry(
            candidate_id=evaluation.candidate_id,
            rank=index + 1,
            overall_score=evaluation.overall_score,
            rationale=(
                f"Rank {index + 1} with overall score {evaluation.overall_score:.4f}."
            ),
        )
        for index, evaluation in enumerate(ordered)
    )

    ranking = StrategyRanking(entries=entries)

    result = validate_strategy_ranking(ranking)
    if not result.valid:
        raise StrategyValidationError("; ".join(i.message for i in result.issues))
    return ranking


def _build_decision(
    candidates: tuple[StrategyCandidate, ...],
    ranking: StrategyRanking,
    *,
    policy_results: dict[str, PolicyResult] | None,
) -> StrategyDecision:
    selected_entry = ranking.entries[0]
    selected_id = selected_entry.candidate_id
    rejected_ids = tuple(entry.candidate_id for entry in ranking.entries[1:])

    selected_candidate = next(
        (c for c in candidates if c.candidate_id == selected_id), None
    )

    supporting_policy: list[str] = []
    supporting_assessment: list[str] = []

    if selected_candidate is not None:
        if policy_results is not None:
            policy = policy_results.get(selected_candidate.plan.plan_id)
            if policy is not None:
                supporting_policy.append(policy.result_id)
        if selected_candidate.assessment is not None:
            supporting_assessment.append(
                selected_candidate.assessment.assessment_id
            )

    rationale = (
        f"Selected {selected_id} (overall score {selected_entry.overall_score:.4f}); "
        f"rejected {list(rejected_ids)}."
    )

    decision = StrategyDecision(
        selected_candidate_id=selected_id,
        rejected_candidate_ids=rejected_ids,
        rationale=rationale,
        supporting_policy=tuple(supporting_policy),
        supporting_assessment=tuple(supporting_assessment),
    )

    result = validate_strategy_decision(decision)
    if not result.valid:
        raise StrategyValidationError("; ".join(i.message for i in result.issues))
    return decision


def select_strategy(
    investigation: Investigation | CanonicalInvestigation,
    candidates: tuple[StrategyCandidate, ...],
    *,
    policy_results: dict[str, PolicyResult] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Strategy:
    """Select a deterministic strategy from a set of candidate plans.

    Evaluates every candidate, ranks them, and selects the preferred plan. The
    investigation and the candidates' plans are never mutated.
    """
    if investigation is None:
        raise StrategyCompositionError("Cannot select a strategy for a None investigation.")
    if not candidates:
        raise StrategySelectionError("At least one candidate is required.")

    for candidate in candidates:
        candidate_result = validate_strategy_candidate(candidate)
        if not candidate_result.valid:
            raise StrategyCompositionError(
                "; ".join(i.message for i in candidate_result.issues)
            )

    identity = strategy_identity(investigation, schema_version=schema_version)

    evaluations = evaluate_candidates(candidates, policy_results=policy_results)
    ranking = rank_candidates(evaluations)
    decision = _build_decision(candidates, ranking, policy_results=policy_results)

    strategy = Strategy(
        strategy_id=identity.strategy_id,
        investigation_id=identity.investigation_id,
        investigation_canonical_id=identity.investigation_canonical_id,
        candidates=candidates,
        evaluations=evaluations,
        ranking=ranking,
        decision=decision,
        summary=StrategySummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    strategy = _rebuild_with_summary(strategy)

    result = validate_strategy(strategy)
    if not result.valid:
        raise StrategyValidationError("; ".join(i.message for i in result.issues))
    return strategy


def _rebuild_with_summary(strategy: Strategy) -> Strategy:
    return Strategy(
        strategy_id=strategy.strategy_id,
        investigation_id=strategy.investigation_id,
        investigation_canonical_id=strategy.investigation_canonical_id,
        candidates=strategy.candidates,
        evaluations=strategy.evaluations,
        ranking=strategy.ranking,
        decision=strategy.decision,
        summary=compute_summary(strategy),
        metadata=deepcopy(strategy.metadata),
        schema_version=strategy.schema_version,
    )


def derive_summary(strategy: Strategy) -> StrategySummary:
    """Derive the immutable :class:`StrategySummary` for a strategy.

    Summary is derived only.
    """
    if strategy is None:
        raise StrategyCompositionError("Cannot derive a summary for None.")
    return compute_summary(strategy)


def validate(
    obj: (
        Strategy
        | StrategyCandidate
        | StrategyEvaluation
        | StrategyScore
        | StrategyRanking
        | StrategyDecision
        | StrategySummary
        | StrategyIdentity
        | None
    ),
) -> Any:
    """Validate a strategy object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.strategy.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Strategy):
        return validate_strategy(obj)
    if isinstance(obj, StrategyCandidate):
        return validate_strategy_candidate(obj)
    if isinstance(obj, StrategyEvaluation):
        return validate_strategy_evaluation(obj)
    if isinstance(obj, StrategyScore):
        return validate_strategy_score(obj)
    if isinstance(obj, StrategyRanking):
        return validate_strategy_ranking(obj)
    if isinstance(obj, StrategyDecision):
        return validate_strategy_decision(obj)
    if isinstance(obj, StrategySummary):
        return validate_strategy_summary(obj)
    if isinstance(obj, StrategyIdentity):
        return validate_strategy_identity(obj)
    return ValidationResult.ok()
