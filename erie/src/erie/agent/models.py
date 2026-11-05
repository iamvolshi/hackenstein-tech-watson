"""Agent-domain models.

The Agent Domain models autonomous runtime participants that consume the ERIE
Engine. An Agent never extends or modifies engine semantics. It owns its
identity, role, declared capabilities, current assignment, and runtime state —
and references to engine objects only.

Agents reference the runtime and engine domains (runtime, session, context,
workflow, strategy, objective, decision, capability) but own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or runtime
randomness. States are descriptive only — they never perform work. Terminal
states are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class AgentState(StrEnum):
    """Descriptive runtime state of an agent.

    State is descriptive only — it never performs work. Terminal states are
    never regressed.
    """

    CREATED = "created"
    IDLE = "idle"
    ASSIGNED = "assigned"
    WORKING = "working"
    WAITING = "waiting"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    OFFLINE = "offline"


class AgentRole(StrEnum):
    """Semantic runtime role of an agent.

    Roles describe responsibility — they do not imply implementation.
    """

    COORDINATOR = "coordinator"
    INVESTIGATOR = "investigator"
    REASONER = "reasoner"
    ANALYST = "analyst"
    REVIEWER = "reviewer"
    OBSERVER = "observer"


class AgentAssignmentKind(StrEnum):
    """Kind of engine object an agent assignment references."""

    WORKFLOW = "workflow"
    OBJECTIVE = "objective"
    DECISION = "decision"
    STRATEGY = "strategy"
    SESSION = "session"


class AgentAssignmentStatus(StrEnum):
    """Derived status of an agent's current assignment."""

    ASSIGNED = "assigned"
    UNASSIGNED = "unassigned"


@dataclass(frozen=True)
class AgentCapability:
    """A declared runtime ability of an agent.

    References a Capability Domain object — never duplicates it. An agent
    advertises capabilities; it does not execute them.
    """

    capability_id: str
    capability_reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.capability_id or not str(self.capability_id).strip():
            raise ValueError("AgentCapability.capability_id is required.")
        if not self.capability_reference or not str(self.capability_reference).strip():
            raise ValueError("AgentCapability.capability_reference is required.")


@dataclass(frozen=True)
class AgentAssignment:
    """The current work assignment of an agent.

    References only — no scheduling and no execution.
    """

    assignment_id: str
    kind: AgentAssignmentKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.assignment_id or not str(self.assignment_id).strip():
            raise ValueError("AgentAssignment.assignment_id is required.")
        if not isinstance(self.kind, AgentAssignmentKind):
            raise ValueError(f"AgentAssignment.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("AgentAssignment.reference is required.")


@dataclass(frozen=True)
class AgentSummary:
    """Immutable, derived summary of an agent.

    Contains only derived agent information.
    """

    agent_id: str = ""
    current_state: AgentState = AgentState.CREATED
    current_role: AgentRole | None = None
    assignment_status: AgentAssignmentStatus = AgentAssignmentStatus.UNASSIGNED
    capability_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.current_state, AgentState):
            raise ValueError(f"AgentSummary.current_state is invalid: {self.current_state!r}.")
        if self.current_role is not None and not isinstance(self.current_role, AgentRole):
            raise ValueError(f"AgentSummary.current_role is invalid: {self.current_role!r}.")
        if not isinstance(self.assignment_status, AgentAssignmentStatus):
            raise ValueError(
                f"AgentSummary.assignment_status is invalid: {self.assignment_status!r}."
            )
        if self.capability_count < 0:
            raise ValueError(
                f"AgentSummary.capability_count must be non-negative, got {self.capability_count}."
            )


@dataclass(frozen=True)
class AgentIdentity:
    """The deterministic identity bundle for an agent.

    ``agent_id`` is derived from the agent name + schema version. Never a UUID,
    timestamp, runtime state, or runtime randomness.
    """

    agent_id: str
    agent_name: str
    schema_version: int = 1


@dataclass(frozen=True)
class Agent:
    """A complete, immutable representation of one autonomous runtime participant.

    Owns its identity, role, declared capabilities, current assignment, and
    runtime state. It never owns engine objects — only references. An Agent
    never extends or modifies engine semantics.
    """

    agent_id: str
    agent_name: str
    role: AgentRole
    state: AgentState = AgentState.CREATED
    capabilities: tuple[AgentCapability, ...] = ()
    assignment: AgentAssignment | None = None
    summary: AgentSummary = field(default_factory=AgentSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.agent_id


__all__ = [
    "Agent",
    "AgentAssignment",
    "AgentAssignmentKind",
    "AgentAssignmentStatus",
    "AgentCapability",
    "AgentIdentity",
    "AgentRole",
    "AgentState",
    "AgentSummary",
]
