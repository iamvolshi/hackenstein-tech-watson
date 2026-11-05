"""Agent-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no orchestration,
no delegation, no scheduling.

Agents consume the ERIE Engine. They never execute engine capabilities, never
invoke LLMs, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.agent.exceptions import (
    AgentCompositionError,
    AgentStateError,
    AgentValidationError,
)
from erie.agent.identity import agent_identity
from erie.agent.identity import (
    canonical_agent_id as _canonical_agent_id,
)
from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentCapability,
    AgentIdentity,
    AgentRole,
    AgentState,
    AgentSummary,
)
from erie.agent.validation import (
    compute_summary,
    state_allows_assignment,
    validate_agent,
    validate_agent_assignment,
    validate_agent_capability,
    validate_agent_identity,
    validate_agent_summary,
    validate_state_transition,
)

__all__ = [
    "create_agent",
    "create_identity",
    "add_capability",
    "assign",
    "clear_assignment",
    "change_state",
    "derive_summary",
    "validate",
]


def create_identity(
    agent_name: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic agent_id.

    Raises :class:`AgentIdentityError` if the name is missing.
    """
    return _canonical_agent_id(agent_name, schema_version=schema_version)


def _rebuild_agent(agent: Agent, **overrides: Any) -> Agent:
    """Return a new Agent with selected fields overridden (immutable)."""
    return Agent(
        agent_id=overrides.get("agent_id", agent.agent_id),
        agent_name=overrides.get("agent_name", agent.agent_name),
        role=deepcopy(overrides.get("role", agent.role)),
        state=deepcopy(overrides.get("state", agent.state)),
        capabilities=deepcopy(overrides.get("capabilities", agent.capabilities)),
        assignment=deepcopy(overrides.get("assignment", agent.assignment)),
        summary=deepcopy(overrides.get("summary", agent.summary)),
        metadata=deepcopy(overrides.get("metadata", agent.metadata)),
        schema_version=overrides.get("schema_version", agent.schema_version),
    )


def _finalize(agent: Agent) -> Agent:
    """Rebuild an agent with its derived summary and validate it."""
    rebuilt = _rebuild_agent(agent, summary=compute_summary(agent))

    result = validate_agent(rebuilt)
    if not result.valid:
        raise AgentValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_agent(
    agent_name: str,
    role: AgentRole,
    *,
    capabilities: tuple[AgentCapability, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Agent:
    """Create a deterministic :class:`Agent` with a semantic role."""
    if not agent_name or not str(agent_name).strip():
        raise AgentCompositionError("An agent name is required.")
    if not isinstance(role, AgentRole):
        raise AgentCompositionError(f"Invalid agent role {role!r}.")

    identity = agent_identity(agent_name, schema_version=schema_version)

    normalized_capabilities = deepcopy(tuple(capabilities)) if capabilities is not None else ()
    for capability in normalized_capabilities:
        if not isinstance(capability, AgentCapability):
            raise AgentCompositionError(
                "Each capability must be an AgentCapability instance."
            )
        capability_result = validate_agent_capability(capability)
        if not capability_result.valid:
            raise AgentCompositionError(
                "; ".join(issue.message for issue in capability_result.issues)
            )

    agent = Agent(
        agent_id=identity.agent_id,
        agent_name=identity.agent_name,
        role=role,
        state=AgentState.CREATED,
        capabilities=normalized_capabilities,
        assignment=None,
        summary=AgentSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(agent)


def add_capability(agent: Agent, capability: AgentCapability) -> Agent:
    """Return a new :class:`Agent` with a declared capability added.

    If a capability with the same ``capability_id`` exists, the existing one is
    replaced. Capabilities are advertised — never executed.
    """
    if agent is None:
        raise AgentCompositionError("Cannot add a capability to None.")
    if not isinstance(capability, AgentCapability):
        raise AgentCompositionError(
            "capability must be an AgentCapability instance."
        )

    capability_result = validate_agent_capability(capability)
    if not capability_result.valid:
        raise AgentCompositionError(
            "; ".join(i.message for i in capability_result.issues)
        )

    new_capabilities: list[AgentCapability] = []
    seen = False
    for existing in agent.capabilities:
        if existing.capability_id == capability.capability_id:
            new_capabilities.append(capability)
            seen = True
        else:
            new_capabilities.append(existing)
    if not seen:
        new_capabilities.append(capability)

    return _finalize(_rebuild_agent(agent, capabilities=tuple(new_capabilities)))


def assign(agent: Agent, assignment: AgentAssignment) -> Agent:
    """Return a new :class:`Agent` with an assignment (immutable).

    The agent transitions to state ``assigned``. Assignments are semantic —
    no scheduling and no execution.
    """
    if agent is None:
        raise AgentCompositionError("Cannot assign a None agent.")
    if not isinstance(assignment, AgentAssignment):
        raise AgentCompositionError(
            "assignment must be an AgentAssignment instance."
        )

    assignment_result = validate_agent_assignment(assignment)
    if not assignment_result.valid:
        raise AgentCompositionError(
            "; ".join(i.message for i in assignment_result.issues)
        )

    transition = validate_state_transition(agent.state, AgentState.ASSIGNED)
    if not transition.valid:
        raise AgentStateError("; ".join(i.message for i in transition.issues))

    return _finalize(
        _rebuild_agent(agent, assignment=assignment, state=AgentState.ASSIGNED)
    )


def clear_assignment(agent: Agent) -> Agent:
    """Return a new :class:`Agent` with its assignment cleared (immutable).

    The agent transitions to state ``idle``.
    """
    if agent is None:
        raise AgentCompositionError("Cannot clear assignment on None.")
    if agent.assignment is None:
        raise AgentCompositionError("The agent has no assignment to clear.")

    transition = validate_state_transition(agent.state, AgentState.IDLE)
    if not transition.valid:
        raise AgentStateError("; ".join(i.message for i in transition.issues))

    return _finalize(
        _rebuild_agent(agent, assignment=None, state=AgentState.IDLE)
    )


def change_state(agent: Agent, state: AgentState) -> Agent:
    """Return a new :class:`Agent` advanced to ``state`` (immutable).

    Transitions are validated; terminal states are never regressed.
    Moving to a state that cannot hold an assignment (e.g. FAILED or
    OFFLINE) implicitly releases the agent's assignment, since the
    declared transition table marks those transitions valid.
    """
    if agent is None:
        raise AgentCompositionError("Cannot change state on None.")

    transition = validate_state_transition(agent.state, state)
    if not transition.valid:
        raise AgentStateError("; ".join(i.message for i in transition.issues))

    assignment = agent.assignment
    if assignment is not None and not state_allows_assignment(state):
        assignment = None

    return _finalize(_rebuild_agent(agent, state=state, assignment=assignment))


def derive_summary(agent: Agent) -> AgentSummary:
    """Derive the immutable :class:`AgentSummary` for an agent.

    Summary is derived only.
    """
    if agent is None:
        raise AgentCompositionError("Cannot derive a summary for None.")
    return compute_summary(agent)


def validate(
    obj: (
        Agent
        | AgentCapability
        | AgentAssignment
        | AgentSummary
        | AgentIdentity
        | None
    ),
) -> Any:
    """Validate an agent object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.agent.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Agent):
        return validate_agent(obj)
    if isinstance(obj, AgentCapability):
        return validate_agent_capability(obj)
    if isinstance(obj, AgentAssignment):
        return validate_agent_assignment(obj)
    if isinstance(obj, AgentSummary):
        return validate_agent_summary(obj)
    if isinstance(obj, AgentIdentity):
        return validate_agent_identity(obj)
    return ValidationResult.fail(
        ValidationIssue(
            code="unsupported_object",
            message=f"Unsupported object type {type(obj).__name__}.",
        )
    )
