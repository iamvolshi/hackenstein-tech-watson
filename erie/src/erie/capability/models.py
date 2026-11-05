"""Capability-domain models.

The Capability Domain answers one question:

  "What semantic capabilities does the engine possess?"

Capability is the engine's self-description. It does not execute, does not
discover plugins, and does not invoke anything. It describes immutable engine
capabilities — what the engine can semantically do, not how an application
invokes it.

A Capability references the engine domains (knowledge, evidence, claims,
entities, relationships, canon, investigation, reasoning, policy, assessment,
planning, execution, workflow, strategy, decision, explanation, memory,
coordination, session, context, objective) but owns none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
Inputs, outputs, constraints, and dependencies are semantic descriptions —
they never execute or orchestrate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class CapabilityKind(StrEnum):
    """Kind of semantic engine function a capability describes."""

    EVIDENCE_EVALUATION = "evidence_evaluation"
    CLAIM_MODELING = "claim_modeling"
    ENTITY_RESOLUTION = "entity_resolution"
    RELATIONSHIP_MODELING = "relationship_modeling"
    INVESTIGATION = "investigation"
    REASONING = "reasoning"
    POLICY_EVALUATION = "policy_evaluation"
    ASSESSMENT = "assessment"
    PLANNING = "planning"
    EXECUTION_MODELING = "execution_modeling"
    WORKFLOW_COMPOSITION = "workflow_composition"
    STRATEGY_SELECTION = "strategy_selection"
    DECISION_RECORDING = "decision_recording"
    EXPLANATION = "explanation"
    MEMORY = "memory"
    COORDINATION = "coordination"
    SESSION_MANAGEMENT = "session_management"
    CONTEXT_MANAGEMENT = "context_management"
    OBJECTIVE_MANAGEMENT = "objective_management"


class CapabilityObjectKind(StrEnum):
    """Kind of engine object a capability input or output describes."""

    KNOWLEDGE = "knowledge"
    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    CANON = "canon"
    INVESTIGATION = "investigation"
    REASONING = "reasoning"
    POLICY = "policy"
    ASSESSMENT = "assessment"
    PLAN = "plan"
    EXECUTION = "execution"
    WORKFLOW = "workflow"
    STRATEGY = "strategy"
    DECISION = "decision"
    EXPLANATION = "explanation"
    MEMORY = "memory"
    COORDINATION = "coordination"
    SESSION = "session"
    CONTEXT = "context"
    OBJECTIVE = "objective"


class CapabilityConstraintKind(StrEnum):
    """Kind of semantic limit a capability declares.

    Constraints never represent infrastructure.
    """

    DETERMINISTIC = "deterministic"
    IMMUTABLE = "immutable"
    VALIDATED = "validated"
    EXPLAINABLE = "explainable"
    COMPOSABLE = "composable"


class CapabilityDependencyKind(StrEnum):
    """Kind of semantic composition relationship between capabilities.

    Dependencies never invoke capabilities.
    """

    REQUIRES = "requires"
    ENHANCES = "enhances"
    PRODUCES_FOR = "produces_for"
    CONSUMES = "consumes"


@dataclass(frozen=True)
class CapabilityInput:
    """A semantic prerequisite of a capability.

    ``kind`` describes the required engine object type — never execution.
    """

    input_id: str
    kind: CapabilityObjectKind
    description: str = ""
    required: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.input_id or not str(self.input_id).strip():
            raise ValueError("CapabilityInput.input_id is required.")
        if not isinstance(self.kind, CapabilityObjectKind):
            raise ValueError(f"CapabilityInput.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class CapabilityOutput:
    """A semantic product of a capability.

    ``kind`` describes the produced engine object type.
    """

    output_id: str
    kind: CapabilityObjectKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.output_id or not str(self.output_id).strip():
            raise ValueError("CapabilityOutput.output_id is required.")
        if not isinstance(self.kind, CapabilityObjectKind):
            raise ValueError(f"CapabilityOutput.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class CapabilityConstraint:
    """A semantic limit of a capability."""

    constraint_id: str
    kind: CapabilityConstraintKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.constraint_id or not str(self.constraint_id).strip():
            raise ValueError("CapabilityConstraint.constraint_id is required.")
        if not isinstance(self.kind, CapabilityConstraintKind):
            raise ValueError(
                f"CapabilityConstraint.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class CapabilityDependency:
    """A semantic composition relationship between capabilities.

    Reads "source [kind] target". Dependencies never invoke capabilities.
    """

    dependency_id: str
    source_capability_id: str
    target_capability_id: str
    kind: CapabilityDependencyKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dependency_id or not str(self.dependency_id).strip():
            raise ValueError("CapabilityDependency.dependency_id is required.")
        if not self.source_capability_id or not str(self.source_capability_id).strip():
            raise ValueError("CapabilityDependency.source_capability_id is required.")
        if not self.target_capability_id or not str(self.target_capability_id).strip():
            raise ValueError("CapabilityDependency.target_capability_id is required.")
        if not isinstance(self.kind, CapabilityDependencyKind):
            raise ValueError(
                f"CapabilityDependency.kind is invalid: {self.kind!r}."
            )


@dataclass(frozen=True)
class CapabilitySummary:
    """Immutable, derived summary of a capability.

    Contains only derived capability information.
    """

    capability_id: str = ""
    input_count: int = 0
    output_count: int = 0
    dependency_count: int = 0
    constraint_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "input_count",
            "output_count",
            "dependency_count",
            "constraint_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"CapabilitySummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class CapabilityIdentity:
    """The deterministic identity bundle for a capability.

    ``capability_id`` is derived from the capability name + schema version.
    Never a UUID, timestamp, runtime state, or storage id.
    """

    capability_id: str
    capability_name: str
    schema_version: int = 1


@dataclass(frozen=True)
class Capability:
    """A complete, immutable description of one semantic engine function.

    Describes inputs, outputs, constraints, and dependencies — it never
    executes, discovers plugins, or invokes anything.
    """

    capability_id: str
    capability_name: str
    kind: CapabilityKind
    description: str = ""
    inputs: tuple[CapabilityInput, ...] = ()
    outputs: tuple[CapabilityOutput, ...] = ()
    constraints: tuple[CapabilityConstraint, ...] = ()
    dependencies: tuple[CapabilityDependency, ...] = ()
    summary: CapabilitySummary = field(default_factory=CapabilitySummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.capability_id


__all__ = [
    "Capability",
    "CapabilityConstraint",
    "CapabilityConstraintKind",
    "CapabilityDependency",
    "CapabilityDependencyKind",
    "CapabilityIdentity",
    "CapabilityInput",
    "CapabilityKind",
    "CapabilityObjectKind",
    "CapabilityOutput",
    "CapabilitySummary",
]
