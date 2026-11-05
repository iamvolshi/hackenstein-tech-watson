"""Agent-domain contracts.

Defines runtime interfaces only — what the Agent layer requires of any
registry/storage backend. No implementations.

Agents consume the ERIE Engine. They never execute engine capabilities, never
invoke LLMs, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentCapability,
    AgentIdentity,
    AgentRole,
    AgentState,
    AgentSummary,
)

__all__ = [
    "AgentRegistry",
    "AgentRepository",
    "AgentValidator",
    "AgentIdentityProvider",
    "create_agent_for_role",
    "get_agent",
    "upsert_agent",
    "is_agent_id",
    "canonical_agent_id",
    "AgentIdentity",
]


def is_agent_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an agent id (``agent_`` prefix)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith("agent_")


def canonical_agent_id(
    agent_name: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.agent.identity import canonical_agent_id as _cid

    return _cid(agent_name, schema_version=schema_version)


def create_agent_for_role(
    engine: "AgentRegistry",
    agent_name: str,
    role: AgentRole,
) -> Agent:
    """Create a deterministic agent for a semantic role."""
    return engine.create_agent(agent_name, role)


def get_agent(repo: "AgentRepository", agent_id: str) -> Agent | None:
    """Fetch an agent by its deterministic ``agent_`` id."""
    if not is_agent_id(agent_id):
        from erie.agent.exceptions import AgentIdentityError

        raise AgentIdentityError(f"{agent_id!r} is not a valid canonical agent id.")
    return repo.get_agent(agent_id)


def upsert_agent(repo: "AgentRepository", agent: Agent) -> Agent:
    """Upsert an agent (idempotent by deterministic canonical id)."""
    return repo.upsert_agent(agent)


@runtime_checkable
class AgentRegistry(Protocol):
    """Registry contract for the ERIE agent layer.

    Implementations must be deterministic: identical inputs must produce
    identical Agents (same agent_id and derived summary).
    """

    @abstractmethod
    def create_agent(self, agent_name: str, role: AgentRole) -> Agent:
        """Create a deterministic agent for a semantic role."""

    @abstractmethod
    def add_capability(
        self, agent: Agent, capability: AgentCapability
    ) -> Agent:
        """Return a new agent with a declared capability added."""

    @abstractmethod
    def assign(self, agent: Agent, assignment: AgentAssignment) -> Agent:
        """Return a new agent with an assignment."""

    @abstractmethod
    def change_state(self, agent: Agent, state: AgentState) -> Agent:
        """Return a new agent advanced to a state."""

    @abstractmethod
    def derive_summary(self, agent: Agent) -> AgentSummary:
        """Derive the immutable agent summary."""


@runtime_checkable
class AgentRepository(Protocol):
    """Storage contract the Agent layer requires of any backend.

    All reads are by deterministic agent id.
    """

    @abstractmethod
    def get_agent(self, agent_id: str) -> Agent | None:
        """Return the agent with ``agent_`` id, or None."""

    @abstractmethod
    def upsert_agent(self, agent: Agent) -> Agent:
        """Insert or replace ``agent`` (idempotent by agent id)."""

    @abstractmethod
    def list_agents(self) -> tuple[Agent, ...]:
        """Return all registered agents."""


@runtime_checkable
class AgentValidator(Protocol):
    """Validation contract for agent objects."""

    @abstractmethod
    def validate_agent(self, agent: Agent) -> bool:
        """Return True if the agent passes validation."""

    @abstractmethod
    def validate_assignment(self, assignment: AgentAssignment) -> bool:
        """Return True if the assignment is valid."""


@runtime_checkable
class AgentIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for agents."""

    @abstractmethod
    def canonical_agent_id(
        self, agent_name: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic agent id from name."""
