"""ERIE Agent Domain.

The Agent Domain models autonomous runtime participants that consume the ERIE
Engine. An Agent never extends or modifies engine semantics. It owns its
identity, role, declared capabilities, current assignment, and runtime state —
and references to engine objects only.

Agents reference the runtime and engine domains (runtime, session, context,
workflow, strategy, objective, decision, capability) but own none of them.

Identity is deterministic: agent_id = "agent_" + sha256(agent_name + "|" +
schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no runtime
randomness.

Agents consume the engine. They do not redefine it. The Agent layer introduces
no LLM APIs, prompts, orchestration, delegation, scheduling, messaging, queues,
workers, HTTP, or storage — those belong to later Runtime milestones.

Architecture:
  - ``erie.agent`` (this package) — Agent Domain implementation:
    immutable agent models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.agent.contracts import (
    AgentIdentityProvider,
    AgentRegistry,
    AgentRepository,
    AgentValidator,
    canonical_agent_id,
    create_agent_for_role,
    get_agent,
    is_agent_id,
    upsert_agent,
)
from erie.agent.exceptions import (
    AgentCompositionError,
    AgentError,
    AgentIdentityError,
    AgentNotFoundError,
    AgentStateError,
    AgentValidationError,
)
from erie.agent.identity import (
    AGENT_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    AgentIdentity,
    agent_identity,
    normalize_agent_name,
)
from erie.agent.lifecycle import (
    add_capability,
    assign,
    change_state,
    clear_assignment,
    create_agent,
    create_identity,
    derive_summary,
    validate,
)
from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentAssignmentKind,
    AgentAssignmentStatus,
    AgentCapability,
    AgentRole,
    AgentState,
    AgentSummary,
)
from erie.agent.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    compute_summary,
    is_valid_state_transition,
    state_allows_assignment,
    validate_agent,
    validate_agent_assignment,
    validate_agent_capability,
    validate_agent_identity,
    validate_agent_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "AGENT_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "AgentIdentity",
    "canonical_agent_id",
    "agent_identity",
    "normalize_agent_name",
    "is_agent_id",
    # Models
    "Agent",
    "AgentState",
    "AgentRole",
    "AgentCapability",
    "AgentAssignment",
    "AgentAssignmentKind",
    "AgentAssignmentStatus",
    "AgentSummary",
    # Lifecycle
    "create_agent",
    "create_identity",
    "add_capability",
    "assign",
    "clear_assignment",
    "change_state",
    "derive_summary",
    "validate",
    # Validation
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "validate_agent",
    "validate_agent_identity",
    "validate_agent_capability",
    "validate_agent_assignment",
    "validate_agent_summary",
    "validate_state_transition",
    "is_valid_state_transition",
    "state_allows_assignment",
    "compute_summary",
    # Contracts
    "AgentRegistry",
    "AgentRepository",
    "AgentValidator",
    "AgentIdentityProvider",
    "create_agent_for_role",
    "get_agent",
    "upsert_agent",
    # Exceptions
    "AgentError",
    "AgentValidationError",
    "AgentIdentityError",
    "AgentCompositionError",
    "AgentStateError",
    "AgentNotFoundError",
]
