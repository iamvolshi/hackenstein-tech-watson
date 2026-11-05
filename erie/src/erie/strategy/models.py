"""Strategy-domain models.

The Strategy Domain answers one question:

  "Given multiple valid plans, which plan should the engine prefer?"

Strategy evaluates, compares, and selects — it never builds plans and never
executes them. Each candidate references one Plan plus optional Workflow,
Assessment, and Reasoning objects. Strategy composes the engine domains; it
never duplicates them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Scores are floats in ``[0, 1]`` where higher is always better. Ranking is
deterministic and reproducible from identical inputs — no randomness, no AI
judgement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.assessment.models import Assessment
from erie.planning.models import Plan
from erie.reasoning.models import ReasoningResult
from erie.workflow.models import Workflow


class StrategyScoreDimension(StrEnum):
    """Independent scoring dimensions of a strategy candidate.

    Each dimension is scored independently; a higher score is always better.
    """

    CONFIDENCE = "confidence"
    COMPLETENESS = "completeness"
    POLICY_COMPLIANCE = "policy_compliance"
    ASSESSMENT_QUALITY = "assessment_quality"
    DEPENDENCY_COMPLEXITY = "dependency_complexity"
    EXECUTION_READINESS = "execution_readiness"
    RISK = "risk"


@dataclass(frozen=True)
class StrategyCandidate:
    """A possible plan under consideration.

    References one Plan and optionally a Workflow, Assessment, and Reasoning
    result. The candidate owns nothing — all references remain in their domains.
    """

    candidate_id: str
    plan: Plan
    workflow: Workflow | None = None
    assessment: Assessment | None = None
    reasoning: ReasoningResult | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.candidate_id or not str(self.candidate_id).strip():
            raise ValueError("StrategyCandidate.candidate_id is required.")
        if self.plan is None:
            raise ValueError("StrategyCandidate.plan is required.")


@dataclass(frozen=True)
class StrategyScore:
    """A deterministic score for one scoring dimension.

    ``value`` is in ``[0, 1]`` and higher is always better. ``weight`` scales
    the dimension's contribution to the overall score.
    """

    dimension: StrategyScoreDimension
    value: float
    weight: float = 1.0
    basis: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.dimension, StrategyScoreDimension):
            raise ValueError(
                f"StrategyScore.dimension is invalid: {self.dimension!r}."
            )
        if self.value < 0.0 or self.value > 1.0:
            raise ValueError(
                f"StrategyScore.value must be in [0, 1], got {self.value}."
            )
        if self.weight <= 0.0:
            raise ValueError(
                f"StrategyScore.weight must be > 0, got {self.weight}."
            )


@dataclass(frozen=True)
class StrategyEvaluation:
    """A deterministic evaluation of a single candidate.

    Contains the per-dimension scores and the derived overall score.
    """

    candidate_id: str
    plan_id: str
    scores: tuple[StrategyScore, ...] = ()
    overall_score: float = 0.0
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.candidate_id or not str(self.candidate_id).strip():
            raise ValueError("StrategyEvaluation.candidate_id is required.")
        if not self.plan_id or not str(self.plan_id).strip():
            raise ValueError("StrategyEvaluation.plan_id is required.")
        if self.overall_score < 0.0 or self.overall_score > 1.0:
            raise ValueError(
                f"StrategyEvaluation.overall_score must be in [0, 1], "
                f"got {self.overall_score}."
            )


@dataclass(frozen=True)
class StrategyRankEntry:
    """A deterministic rank entry for one candidate."""

    candidate_id: str
    rank: int
    overall_score: float
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.candidate_id or not str(self.candidate_id).strip():
            raise ValueError("StrategyRankEntry.candidate_id is required.")
        if self.rank < 1:
            raise ValueError(
                f"StrategyRankEntry.rank must be >= 1, got {self.rank}."
            )
        if self.overall_score < 0.0 or self.overall_score > 1.0:
            raise ValueError(
                f"StrategyRankEntry.overall_score must be in [0, 1], "
                f"got {self.overall_score}."
            )


@dataclass(frozen=True)
class StrategyRanking:
    """A deterministic ordering of candidates by overall score."""

    entries: tuple[StrategyRankEntry, ...] = ()


@dataclass(frozen=True)
class StrategyDecision:
    """The engine's selection among strategy candidates.

    A decision never mutates candidates. ``supporting_policy`` and
    ``supporting_assessment`` hold the ids of the policy/assessment results
    that supported the selected candidate.
    """

    selected_candidate_id: str
    rejected_candidate_ids: tuple[str, ...] = ()
    rationale: str = ""
    supporting_policy: tuple[str, ...] = ()
    supporting_assessment: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.selected_candidate_id or not str(self.selected_candidate_id).strip():
            raise ValueError("StrategyDecision.selected_candidate_id is required.")
        if self.selected_candidate_id in self.rejected_candidate_ids:
            raise ValueError(
                "StrategyDecision.selected_candidate_id must not be in rejected_candidate_ids."
            )


@dataclass(frozen=True)
class StrategySummary:
    """Immutable, derived summary of a strategy.

    Contains only derived strategy information.
    """

    strategy_id: str = ""
    candidate_count: int = 0
    selected_candidate_id: str | None = None
    highest_score: float = 0.0
    lowest_score: float = 0.0
    average_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.candidate_count < 0:
            raise ValueError(
                f"StrategySummary.candidate_count must be non-negative, "
                f"got {self.candidate_count}."
            )
        for name in ("highest_score", "lowest_score", "average_score"):
            val = getattr(self, name)
            if val < 0.0 or val > 1.0:
                raise ValueError(
                    f"StrategySummary.{name} must be in [0, 1], got {val}."
                )


@dataclass(frozen=True)
class StrategyIdentity:
    """The deterministic identity bundle for a strategy.

    ``strategy_id`` is derived from the investigation id + schema version.
    Never a UUID, timestamp, runtime state, or storage id.
    """

    strategy_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Strategy:
    """A complete, immutable strategy for an investigation.

    The Strategy composes candidates, evaluations, a ranking, a decision, and a
    summary. Strategy evaluates and selects — it never builds or executes
    plans.
    """

    strategy_id: str
    investigation_id: str
    investigation_canonical_id: str
    candidates: tuple[StrategyCandidate, ...] = ()
    evaluations: tuple[StrategyEvaluation, ...] = ()
    ranking: StrategyRanking = field(default_factory=StrategyRanking)
    decision: StrategyDecision | None = None
    summary: StrategySummary = field(default_factory=StrategySummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.strategy_id


__all__ = [
    "Strategy",
    "StrategyCandidate",
    "StrategyDecision",
    "StrategyEvaluation",
    "StrategyIdentity",
    "StrategyRankEntry",
    "StrategyRanking",
    "StrategyScore",
    "StrategyScoreDimension",
    "StrategySummary",
    "Assessment",
    "Plan",
    "ReasoningResult",
    "Workflow",
]
