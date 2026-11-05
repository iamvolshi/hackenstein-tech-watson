"""Strategy-domain validation.

Engine invariants only. No infrastructure validation, no execution/scheduling
checks. Validation recomputes deterministic identity and checks structural
invariants: candidate integrity, unique ranks, deterministic ordering, exactly
one selected strategy, score bounds, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.strategy.identity import (
    canonical_strategy_id as _canonical_strategy_id,
)
from erie.strategy.identity import (
    normalize_investigation_id,
)
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyIdentity,
    StrategyRanking,
    StrategyScore,
    StrategyScoreDimension,
    StrategySummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_strategy",
    "validate_strategy_identity",
    "validate_strategy_candidate",
    "validate_strategy_score",
    "validate_strategy_evaluation",
    "validate_strategy_ranking",
    "validate_strategy_decision",
    "validate_strategy_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a strategy object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def compute_summary(strategy: Strategy) -> StrategySummary:
    """Derive the strategy summary deterministically from a strategy."""
    scores = [evaluation.overall_score for evaluation in strategy.evaluations]
    highest = round(max(scores), 4) if scores else 0.0
    lowest = round(min(scores), 4) if scores else 0.0
    average = round(sum(scores) / len(scores), 4) if scores else 0.0

    return StrategySummary(
        strategy_id=strategy.strategy_id,
        candidate_count=len(strategy.candidates),
        selected_candidate_id=(
            strategy.decision.selected_candidate_id
            if strategy.decision is not None
            else None
        ),
        highest_score=highest,
        lowest_score=lowest,
        average_score=average,
    )


def validate_strategy_identity(identity: StrategyIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`StrategyIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "StrategyIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.strategy_id or not identity.strategy_id.startswith("strategy_"):
        issues.append(
            _issue("invalid_strategy_id", "strategy_id must be a 'strategy_' id.")
        )

    if not identity.investigation_id or not str(identity.investigation_id).strip():
        issues.append(
            _issue("missing_investigation_id", "investigation_id must be non-empty.")
        )

    if normalize_investigation_id(identity.investigation_id):
        expected = _canonical_strategy_id(
            identity.investigation_id, schema_version=identity.schema_version
        )
        if identity.strategy_id != expected:
            issues.append(
                _issue(
                    "strategy_id_mismatch",
                    f"strategy_id {identity.strategy_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_score(score: StrategyScore | None) -> ValidationResult:
    """Validate a :class:`StrategyScore`: dimension, bounds, weight."""
    if score is None:
        return ValidationResult.fail(
            _issue("missing_score", "StrategyScore must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(score.dimension, StrategyScoreDimension):
        issues.append(
            _issue("invalid_dimension", f"Unknown dimension {score.dimension!r}.")
        )

    if score.value < 0.0 or score.value > 1.0:
        issues.append(
            _issue("score_out_of_range", f"Score must be in [0, 1], got {score.value}.")
        )

    if score.weight <= 0.0:
        issues.append(
            _issue("invalid_weight", f"Score weight must be > 0, got {score.weight}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_candidate(candidate: StrategyCandidate | None) -> ValidationResult:
    """Validate a :class:`StrategyCandidate`: identity and reference integrity."""
    if candidate is None:
        return ValidationResult.fail(
            _issue("missing_candidate", "StrategyCandidate must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not candidate.candidate_id or not str(candidate.candidate_id).strip():
        issues.append(
            _issue("missing_candidate_id", "StrategyCandidate.candidate_id is required.")
        )

    if candidate.plan is None:
        issues.append(_issue("missing_plan", "StrategyCandidate.plan is required."))
        return ValidationResult(valid=False, issues=tuple(issues))

    if candidate.workflow is not None and candidate.workflow.plan_id != candidate.plan.plan_id:
        issues.append(
            _issue(
                "workflow_plan_mismatch",
                "Workflow must reference the candidate's plan.",
            )
        )

    if candidate.assessment is not None:
        if (
            candidate.assessment.investigation_canonical_id
            != candidate.plan.investigation_canonical_id
        ):
            issues.append(
                _issue(
                    "assessment_investigation_mismatch",
                    "Assessment must reference the candidate's investigation.",
                )
            )

    if candidate.reasoning is not None:
        if (
            candidate.reasoning.investigation_canonical_id
            != candidate.plan.investigation_canonical_id
        ):
            issues.append(
                _issue(
                    "reasoning_investigation_mismatch",
                    "Reasoning must reference the candidate's investigation.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_evaluation(
    evaluation: StrategyEvaluation | None,
) -> ValidationResult:
    """Validate a :class:`StrategyEvaluation`: scores, overall consistency."""
    if evaluation is None:
        return ValidationResult.fail(
            _issue("missing_evaluation", "StrategyEvaluation must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not evaluation.candidate_id or not str(evaluation.candidate_id).strip():
        issues.append(
            _issue(
                "missing_candidate_id",
                "StrategyEvaluation.candidate_id is required.",
            )
        )

    if not evaluation.plan_id or not str(evaluation.plan_id).strip():
        issues.append(
            _issue("missing_plan_id", "StrategyEvaluation.plan_id is required.")
        )

    if evaluation.overall_score < 0.0 or evaluation.overall_score > 1.0:
        issues.append(
            _issue(
                "overall_out_of_range",
                f"overall_score must be in [0, 1], got {evaluation.overall_score}.",
            )
        )

    seen_dimensions: set[StrategyScoreDimension] = set()
    total_weight = 0.0
    weighted = 0.0
    for i, score in enumerate(evaluation.scores):
        score_result = validate_strategy_score(score)
        for issue in score_result.issues:
            issues.append(_issue(issue.code, f"Score {i}: {issue.message}"))
        if score.dimension in seen_dimensions:
            issues.append(
                _issue(
                    "duplicate_dimension",
                    f"Duplicate score for dimension {score.dimension!r}.",
                )
            )
        seen_dimensions.add(score.dimension)
        total_weight += score.weight
        weighted += score.value * score.weight

    if total_weight > 0:
        expected_overall = round(weighted / total_weight, 4)
        if evaluation.overall_score != expected_overall:
            issues.append(
                _issue(
                    "overall_score_mismatch",
                    f"overall_score {evaluation.overall_score} must equal the "
                    f"weighted mean {expected_overall}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_ranking(ranking: StrategyRanking | None) -> ValidationResult:
    """Validate a :class:`StrategyRanking`: unique ranks, deterministic order."""
    if ranking is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    seen_ids: set[str] = set()
    for i, entry in enumerate(ranking.entries):
        if not entry.candidate_id or not str(entry.candidate_id).strip():
            issues.append(
                _issue("missing_candidate_id", f"Rank entry {i} has no candidate_id.")
            )
        if entry.rank < 1:
            issues.append(
                _issue("invalid_rank", f"Rank must be >= 1, got {entry.rank}.")
            )
        if entry.overall_score < 0.0 or entry.overall_score > 1.0:
            issues.append(
                _issue(
                    "score_out_of_range",
                    f"Rank entry {i} score must be in [0, 1].",
                )
            )
        if entry.candidate_id in seen_ids:
            issues.append(
                _issue(
                    "duplicate_candidate_in_ranking",
                    f"Candidate {entry.candidate_id!r} appears more than once.",
                )
            )
        seen_ids.add(entry.candidate_id)
        if entry.rank != i + 1:
            issues.append(
                _issue(
                    "non_sequential_rank",
                    f"Ranks must be sequential 1..N; expected {i + 1}, got {entry.rank}.",
                )
            )

    # Deterministic ordering: scores non-increasing; ties broken by id ascending.
    for i in range(1, len(ranking.entries)):
        prev = ranking.entries[i - 1]
        curr = ranking.entries[i]
        if curr.overall_score > prev.overall_score:
            issues.append(
                _issue(
                    "unordered_ranking",
                    "Ranking entries must be ordered by descending overall score.",
                )
            )
        elif (
            curr.overall_score == prev.overall_score
            and curr.candidate_id < prev.candidate_id
        ):
            issues.append(
                _issue(
                    "unordered_tie_break",
                    "Tied scores must be broken by ascending candidate_id.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_decision(decision: StrategyDecision | None) -> ValidationResult:
    """Validate a :class:`StrategyDecision`: exactly one selected, no overlap."""
    if decision is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not decision.selected_candidate_id or not str(
        decision.selected_candidate_id
    ).strip():
        issues.append(
            _issue(
                "missing_selected",
                "StrategyDecision.selected_candidate_id is required.",
            )
        )

    if decision.selected_candidate_id in decision.rejected_candidate_ids:
        issues.append(
            _issue(
                "selected_in_rejected",
                "The selected candidate must not also be rejected.",
            )
        )

    if len(set(decision.rejected_candidate_ids)) != len(decision.rejected_candidate_ids):
        issues.append(
            _issue(
                "duplicate_rejected",
                "rejected_candidate_ids must not contain duplicates.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_strategy_summary(summary: StrategySummary | None) -> ValidationResult:
    """Validate a :class:`StrategySummary`: bounds and consistency."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if summary.candidate_count < 0:
        issues.append(
            _issue("negative_count", "candidate_count must be non-negative.")
        )

    for name in ("highest_score", "lowest_score", "average_score"):
        val = getattr(summary, name)
        if val < 0.0 or val > 1.0:
            issues.append(
                _issue(
                    "score_out_of_range",
                    f"StrategySummary.{name} must be in [0, 1], got {val}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: StrategySummary, computed: StrategySummary) -> bool:
    return (
        stored.strategy_id == computed.strategy_id
        and stored.candidate_count == computed.candidate_count
        and stored.selected_candidate_id == computed.selected_candidate_id
        and stored.highest_score == computed.highest_score
        and stored.lowest_score == computed.lowest_score
        and stored.average_score == computed.average_score
    )


def validate_strategy(strategy: Strategy | None) -> ValidationResult:
    """Validate a :class:`Strategy`: identity, candidates, ranking, decision."""
    if strategy is None:
        return ValidationResult.fail(
            _issue("missing_strategy", "Strategy must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not strategy.strategy_id or not strategy.strategy_id.startswith("strategy_"):
        issues.append(
            _issue("invalid_strategy_id", "strategy_id must be a 'strategy_' id.")
        )

    if normalize_investigation_id(strategy.investigation_id):
        expected = _canonical_strategy_id(
            strategy.investigation_id, schema_version=strategy.schema_version
        )
        if strategy.strategy_id != expected:
            issues.append(
                _issue(
                    "strategy_id_mismatch",
                    f"strategy_id {strategy.strategy_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Candidate integrity.
    candidate_ids: set[str] = set()
    for i, candidate in enumerate(strategy.candidates):
        candidate_result = validate_strategy_candidate(candidate)
        for issue in candidate_result.issues:
            issues.append(_issue(issue.code, f"Candidate {i}: {issue.message}"))
        if candidate.candidate_id in candidate_ids:
            issues.append(
                _issue(
                    "duplicate_candidate_id",
                    f"Duplicate candidate_id {candidate.candidate_id!r}.",
                )
            )
        candidate_ids.add(candidate.candidate_id)

    # Evaluation integrity: one per candidate, plan ids consistent.
    evaluated_ids: set[str] = set()
    for i, evaluation in enumerate(strategy.evaluations):
        evaluation_result = validate_strategy_evaluation(evaluation)
        for issue in evaluation_result.issues:
            issues.append(_issue(issue.code, f"Evaluation {i}: {issue.message}"))
        if evaluation.candidate_id in evaluated_ids:
            issues.append(
                _issue(
                    "duplicate_evaluation",
                    f"Duplicate evaluation for {evaluation.candidate_id!r}.",
                )
            )
        evaluated_ids.add(evaluation.candidate_id)

    if evaluated_ids != candidate_ids:
        issues.append(
            _issue(
                "evaluation_candidate_mismatch",
                "Evaluations must cover exactly the strategy candidates.",
            )
        )

    for evaluation in strategy.evaluations:
        matching_candidate: StrategyCandidate | None = None
        for cand in strategy.candidates:
            if cand.candidate_id == evaluation.candidate_id:
                matching_candidate = cand
                break
        if matching_candidate is not None and evaluation.plan_id != matching_candidate.plan.plan_id:
            issues.append(
                _issue(
                    "evaluation_plan_mismatch",
                    f"Evaluation {evaluation.candidate_id!r} references the wrong plan.",
                )
            )

    # Ranking integrity.
    ranking_result = validate_strategy_ranking(strategy.ranking)
    for issue in ranking_result.issues:
        issues.append(issue)
    for entry in strategy.ranking.entries:
        if entry.candidate_id not in candidate_ids:
            issues.append(
                _issue(
                    "ranking_unknown_candidate",
                    f"Ranking references unknown candidate {entry.candidate_id!r}.",
                )
            )

    # Decision integrity.
    decision_result = validate_strategy_decision(strategy.decision)
    for issue in decision_result.issues:
        issues.append(issue)
    if strategy.decision is not None:
        if strategy.decision.selected_candidate_id not in candidate_ids:
            issues.append(
                _issue(
                    "selected_unknown_candidate",
                    "Selected candidate must be one of the strategy candidates.",
                )
            )
        expected_rejected = candidate_ids - {
            strategy.decision.selected_candidate_id
        }
        if set(strategy.decision.rejected_candidate_ids) != expected_rejected:
            issues.append(
                _issue(
                    "rejected_candidates_incomplete",
                    "rejected_candidate_ids must be exactly the other candidates.",
                )
            )

    # Summary consistency.
    if not strategy.evaluations and strategy.candidates:
        issues.append(
            _issue("missing_evaluations", "Candidates require evaluations.")
        )
    computed_summary = compute_summary(strategy)
    if not _summary_fields_match(strategy.summary, computed_summary):
        issues.append(
            _issue("summary_consistency", "Strategy.summary must match the derived summary.")
        )
    summary_result = validate_strategy_summary(strategy.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
