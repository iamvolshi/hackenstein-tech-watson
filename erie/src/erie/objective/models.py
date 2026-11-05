"""Objective-domain models.

The Objective Domain answers one question:

  "What is the engine trying to accomplish?"

Objective represents purpose. Planning determines how, Execution performs work,
Workflow tracks progress, and Objective defines the desired outcome. An
Objective describes intent only — it never performs work and never schedules
work.

An Objective may reference an Investigation, Plan, Workflow, Assessment,
Strategy, or Decision. References only — never copies.

Objective references the engine domains (investigation, planning, workflow,
assessment, strategy, decision, context, memory) but owns none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
States are semantic — they never perform behavior. Terminal states are never
regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ObjectiveKind(StrEnum):
    """Kind of desired engine outcome.

    Objectives describe intent only.
    """

    RESOLVE_INVESTIGATION = "resolve_investigation"
    ESTABLISH_CHRONOLOGY = "establish_chronology"
    CORROBORATE_CLAIM = "corroborate_claim"
    VALIDATE_ENTITY = "validate_entity"
    STRENGTHEN_EVIDENCE = "strengthen_evidence"
    IMPROVE_CONFIDENCE = "improve_confidence"
    COMPLETE_WORKFLOW = "complete_workflow"


class ObjectiveState(StrEnum):
    """Semantic state of an objective.

    State never performs behavior. Terminal states are never regressed.
    """

    DEFINED = "defined"
    ACTIVE = "active"
    BLOCKED = "blocked"
    ACHIEVED = "achieved"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ObjectivePriority(StrEnum):
    """Deterministic importance of an objective.

    Priority is semantic — it never schedules work.
    """

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ObjectiveDependencyKind(StrEnum):
    """Kind of semantic relationship between objectives.

    Dependencies describe semantic relationships only.
    """

    REQUIRES = "requires"
    BLOCKED_BY = "blocked_by"
    CONTRIBUTES_TO = "contributes_to"
    INDEPENDENT = "independent"


class ObjectiveReferenceKind(StrEnum):
    """Kind of engine object an objective references."""

    INVESTIGATION = "investigation"
    PLAN = "plan"
    WORKFLOW = "workflow"
    ASSESSMENT = "assessment"
    STRATEGY = "strategy"
    DECISION = "decision"


@dataclass(frozen=True)
class ObjectiveReference:
    """A reference to a single engine object linked to an objective.

    References only — never copies.
    """

    reference_id: str
    kind: ObjectiveReferenceKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.reference_id or not str(self.reference_id).strip():
            raise ValueError("ObjectiveReference.reference_id is required.")
        if not isinstance(self.kind, ObjectiveReferenceKind):
            raise ValueError(
                f"ObjectiveReference.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("ObjectiveReference.reference is required.")


@dataclass(frozen=True)
class ObjectiveDependency:
    """A semantic dependency on another objective.

    Reads "source [kind] target" — e.g., this objective requires another.
    """

    dependency_id: str
    source_objective_id: str
    target_objective_id: str
    kind: ObjectiveDependencyKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dependency_id or not str(self.dependency_id).strip():
            raise ValueError("ObjectiveDependency.dependency_id is required.")
        if not self.source_objective_id or not str(self.source_objective_id).strip():
            raise ValueError("ObjectiveDependency.source_objective_id is required.")
        if not self.target_objective_id or not str(self.target_objective_id).strip():
            raise ValueError("ObjectiveDependency.target_objective_id is required.")
        if not isinstance(self.kind, ObjectiveDependencyKind):
            raise ValueError(
                f"ObjectiveDependency.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class ObjectiveSummary:
    """Immutable, derived summary of an objective.

    Contains only derived objective information.
    """

    objective_id: str = ""
    objective_kind: ObjectiveKind | None = None
    current_state: ObjectiveState = ObjectiveState.DEFINED
    priority: ObjectivePriority = ObjectivePriority.MEDIUM
    dependency_count: int = 0
    linked_workflow_count: int = 0
    linked_plan_count: int = 0
    linked_decision_count: int = 0
    linked_investigation_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.objective_kind is not None and not isinstance(self.objective_kind, ObjectiveKind):
            raise ValueError(
                f"ObjectiveSummary.objective_kind is invalid: {self.objective_kind!r}."
            )
        if not isinstance(self.current_state, ObjectiveState):
            raise ValueError(
                f"ObjectiveSummary.current_state is invalid: {self.current_state!r}."
            )
        if not isinstance(self.priority, ObjectivePriority):
            raise ValueError(
                f"ObjectiveSummary.priority is invalid: {self.priority!r}."
            )
        for name in (
            "dependency_count",
            "linked_workflow_count",
            "linked_plan_count",
            "linked_decision_count",
            "linked_investigation_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"ObjectiveSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class ObjectiveIdentity:
    """The deterministic identity bundle for an objective.

    ``objective_id`` is derived from the investigation id + objective kind +
    schema version. Never a UUID, timestamp, runtime state, or storage id.
    """

    objective_id: str
    investigation_id: str
    objective_kind: ObjectiveKind
    schema_version: int = 1


@dataclass(frozen=True)
class Objective:
    """A complete, immutable representation of a desired engine outcome.

    Defines purpose with a state, priority, dependencies on other objectives,
    and references to engine objects. Objectives never perform work.
    """

    objective_id: str
    investigation_id: str
    objective_kind: ObjectiveKind
    description: str = ""
    state: ObjectiveState = ObjectiveState.DEFINED
    priority: ObjectivePriority = ObjectivePriority.MEDIUM
    dependencies: tuple[ObjectiveDependency, ...] = ()
    references: tuple[ObjectiveReference, ...] = ()
    summary: ObjectiveSummary = field(default_factory=ObjectiveSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.objective_id


__all__ = [
    "Objective",
    "ObjectiveDependency",
    "ObjectiveDependencyKind",
    "ObjectiveIdentity",
    "ObjectiveKind",
    "ObjectivePriority",
    "ObjectiveReference",
    "ObjectiveReferenceKind",
    "ObjectiveState",
    "ObjectiveSummary",
]
