"""Planning-domain models.

The Planning Domain answers one question:

  "Given the current Investigation, Reasoning, Policy, and Assessment, what
   deterministic plan should the engine produce?"

Planning consumes the engine domains (investigation, reasoning, policy,
assessment) and produces an ordered, immutable plan of objectives and steps.
It never executes them and never owns the domains it consumes.

All models are frozen dataclasses with ``__post_init__`` bounds checking,
mirroring the investigation/reasoning/assessment domain patterns. Priorities
are deterministic and reproducible from identical inputs. No UUIDs, no
timestamps, no runtime state participate in identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class PlanObjectiveKind(StrEnum):
    """Kind of investigation objective a plan pursues.

    Objectives are descriptive — they are not executable actions.
    """

    RESOLVE_CONFLICT = "resolve_conflict"
    STRENGTHEN_EVIDENCE = "strengthen_evidence"
    IMPROVE_CHRONOLOGY = "improve_chronology"
    VERIFY_ENTITY = "verify_entity"
    RESOLVE_UNSUPPORTED_CLAIM = "resolve_unsupported_claim"


class PlanDependencyKind(StrEnum):
    """Kind of ordering constraint between plan steps.

    Dependencies are semantic — they do not schedule execution.
    """

    REQUIRES = "requires"
    BLOCKS = "blocks"
    OPTIONAL = "optional"
    PARALLEL = "parallel"


class PlanConstraintKind(StrEnum):
    """Kind of engine rule constraining a plan."""

    EVIDENCE_REQUIRED = "evidence_required"
    POLICY_THRESHOLD = "policy_threshold"
    CONFIDENCE_THRESHOLD = "confidence_threshold"
    PREREQUISITE_COMPLETION = "prerequisite_completion"


class PlanPriority(StrEnum):
    """Deterministic priority level of a plan or step."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True)
class PlanObjective:
    """An investigation objective that a plan pursues.

    Objectives are descriptive and deterministic — they are not executable
    actions.
    """

    objective_id: str
    kind: PlanObjectiveKind
    description: str = ""
    source: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.objective_id or not str(self.objective_id).strip():
            raise ValueError("PlanObjective.objective_id is required.")
        if not isinstance(self.kind, PlanObjectiveKind):
            raise ValueError(f"PlanObjective.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class PlanDependency:
    """A semantic ordering constraint between plan steps.

    ``target_step_id`` is the step this dependency references. Ordering
    semantics: ``requires``/``blocks``/``optional`` place the target before this
    step; ``parallel`` imposes no ordering. Dependencies never schedule
    execution.
    """

    dependency_id: str
    kind: PlanDependencyKind
    target_step_id: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dependency_id or not str(self.dependency_id).strip():
            raise ValueError("PlanDependency.dependency_id is required.")
        if not isinstance(self.kind, PlanDependencyKind):
            raise ValueError(f"PlanDependency.kind is invalid: {self.kind!r}.")
        if not self.target_step_id or not str(self.target_step_id).strip():
            raise ValueError("PlanDependency.target_step_id is required.")


@dataclass(frozen=True)
class PlanConstraint:
    """An engine rule constraining a plan.

    ``value`` optionally carries a numeric bound (e.g., a confidence or policy
    threshold in ``[0, 1]``).
    """

    constraint_id: str
    kind: PlanConstraintKind
    description: str = ""
    value: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.constraint_id or not str(self.constraint_id).strip():
            raise ValueError("PlanConstraint.constraint_id is required.")
        if not isinstance(self.kind, PlanConstraintKind):
            raise ValueError(f"PlanConstraint.kind is invalid: {self.kind!r}.")
        if self.value is not None and (self.value < 0.0 or self.value > 1.0):
            raise ValueError(
                f"PlanConstraint.value must be in [0, 1] or None, got {self.value}."
            )


@dataclass(frozen=True)
class PlanStep:
    """A deterministic work item in a plan.

    Every step carries an identifier, objective, rationale, dependencies,
    priority, and expected outcome. Steps are immutable.
    """

    step_id: str
    objective: PlanObjective
    rationale: str
    dependencies: tuple[PlanDependency, ...] = ()
    priority: PlanPriority = PlanPriority.MEDIUM
    priority_value: float = 0.5
    expected_outcome: str = ""
    constraints: tuple[PlanConstraint, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_id or not str(self.step_id).strip():
            raise ValueError("PlanStep.step_id is required.")
        if not self.rationale or not str(self.rationale).strip():
            raise ValueError("PlanStep.rationale is required.")
        if not isinstance(self.priority, PlanPriority):
            raise ValueError(f"PlanStep.priority is invalid: {self.priority!r}.")
        if self.priority_value < 0.0 or self.priority_value > 1.0:
            raise ValueError(
                f"PlanStep.priority_value must be in [0, 1], got {self.priority_value}."
            )


@dataclass(frozen=True)
class PlanSummary:
    """Immutable summary of a plan's structure.

    Contains only derived plan information.
    """

    plan_id: str = ""
    step_count: int = 0
    objective_count: int = 0
    dependency_count: int = 0
    constraint_count: int = 0
    overall_priority: PlanPriority = PlanPriority.LOW
    ordered: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("step_count", "objective_count", "dependency_count", "constraint_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(f"PlanSummary.{name} must be non-negative, got {val}.")
        if not isinstance(self.overall_priority, PlanPriority):
            raise ValueError(
                f"PlanSummary.overall_priority is invalid: {self.overall_priority!r}."
            )


@dataclass(frozen=True)
class Plan:
    """A complete, immutable plan for an investigation.

    The Plan composes objectives, steps, and constraints into a single ordered
    object. It is produced deterministically from engine inputs and never
    executes anything.
    """

    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    objectives: tuple[PlanObjective, ...] = ()
    steps: tuple[PlanStep, ...] = ()
    constraints: tuple[PlanConstraint, ...] = ()
    summary: PlanSummary = field(default_factory=PlanSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.plan_id


@dataclass(frozen=True)
class PlanResult:
    """The deterministic diagnostic report of a plan.

    Describes the plan's structure: the ordered step ids, whether ordering is
    consistent, detected cycles, and unresolved dependencies. Produced from
    identical plan content, the report is always reproducible.
    """

    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    ordered_step_ids: tuple[str, ...] = ()
    has_cycles: bool = False
    unresolved_dependencies: tuple[str, ...] = ()
    messages: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanIdentity:
    """The deterministic identity bundle for a plan.

    ``plan_id`` is derived from the investigation's canonical id + schema
    version. Never a UUID, timestamp, runtime state, or storage id.
    """

    plan_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


__all__ = [
    "Plan",
    "PlanConstraint",
    "PlanConstraintKind",
    "PlanDependency",
    "PlanDependencyKind",
    "PlanIdentity",
    "PlanObjective",
    "PlanObjectiveKind",
    "PlanPriority",
    "PlanResult",
    "PlanStep",
    "PlanSummary",
]
