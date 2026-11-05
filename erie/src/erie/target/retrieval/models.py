"""Target-directed retrieval planning models.

ERIE-005 — the deterministic bridge from Target cognition to evidence
acquisition. This module defines the planning primitives that translate an
Active Target's unsatisfied Satisfaction Criteria into a deterministic retrieval
plan: what evidence is needed, how to look for it, and why.

This is planning only.  No retrieval is performed, no semantic model is invoked,
and no ranking occurs.  The planner prepares ERIE for criterion-driven retrieval.

Architecture:

    ActiveTarget
        -> plan_retrieval()
            -> RetrievalPlan
                -> RetrievalStep (one per retrieval need)
                    -> criterion_ids (which criteria it serves)
                -> CriterionCoverage (maps each criterion to expected evidence)

Every ID is deterministic (sha256-based) so identical inputs yield identical
plans — the working set is idempotent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

__all__ = [
    "CriterionCoverage",
    "PlanState",
    "RetrievalMode",
    "RetrievalNeed",
    "RetrievalPlan",
    "RetrievalStep",
]


class RetrievalMode(StrEnum):
    """How evidence for a criterion should be retrieved.

    These are *modes* — the planner declares which mode applies; an execution
    stage later selects a strategy that honours the mode.  ``semantic`` exists
    as a fallback mode but is not implemented by this module.
    """

    EXACT = "exact"
    ENTITY = "entity"
    EVENT = "event"
    RELATIONSHIP = "relationship"
    TEMPORAL = "temporal"
    CONTRADICTION = "contradiction"
    SEMANTIC = "semantic"


class PlanState(StrEnum):
    """The plan's overall status relative to the target."""

    COMPLETE = "complete"
    PENDING = "pending"
    EMPTY = "empty"


@dataclass(frozen=True)
class RetrievalNeed:
    """A deterministic representation of what evidence is needed.

    Derived from unsatisfied criteria: the criterion's ``kind`` determines the
    retrieval mode, the evaluation's ``missing_evidence`` feeds query terms,
    and the criterion's ``weight`` / ``blocking`` status determines priority.
    """

    need_id: str
    criterion_ids: tuple[str, ...]
    mode: RetrievalMode
    query_terms: tuple[str, ...]
    expected_evidence_kind: str
    evidence_description: str
    priority: int
    reason: str


@dataclass(frozen=True)
class RetrievalStep:
    """A single planned retrieval action.

    Every step exists because at least one criterion remains unsatisfied.
    """

    step_id: str
    target_id: str
    plan_id: str
    need_id: str
    criterion_ids: tuple[str, ...]
    mode: RetrievalMode
    query_terms: tuple[str, ...]
    expected_evidence_kind: str
    priority: int
    reason: str
    evidence_description: str


@dataclass(frozen=True)
class CriterionCoverage:
    """Expected mapping from a criterion to the evidence that could satisfy it.

    This is the deterministic bridge: "this evidence matters because it helps
    satisfy Criterion X."  ``satisfied_by`` holds evidence IDs that already
    satisfy the criterion (empty during planning when the criterion is
    unsatisfied).
    """

    criterion_id: str
    criterion_description: str
    criterion_kind: str
    expected_evidence_kinds: tuple[str, ...]
    satisfied_by: tuple[str, ...] = ()


@dataclass(frozen=True)
class RetrievalPlan:
    """A deterministic retrieval plan derived from an Active Target.

    The planner does not retrieve, rank, or invoke any model.  It produces
    steps that future pipeline stages can execute.
    """

    plan_id: str
    target_id: str
    state: PlanState
    steps: tuple[RetrievalStep, ...] = ()
    coverage: tuple[CriterionCoverage, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
