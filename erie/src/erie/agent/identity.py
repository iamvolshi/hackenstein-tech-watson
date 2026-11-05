"""Deterministic agent identity.

ERIE-authoritative identity strategy — the agent_id is derived from the agent
name + schema version, not from execution state.

  agent_id = "agent_" + sha256(agent_name + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no runtime randomness
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.agent.exceptions import AgentIdentityError
from erie.agent.models import AgentIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "AGENT_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_agent_id",
    "agent_identity",
    "is_agent_id",
    "normalize_agent_name",
    "AgentIdentity",
]

IDENTITY_HASH_LENGTH = 16
AGENT_PREFIX = "agent_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_agent_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an agent id (``agent_`` prefix)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith(AGENT_PREFIX)


def normalize_agent_name(name: str | None) -> str:
    """Normalize an agent name for identity derivation."""
    if not name:
        return ""
    return str(name).lower().strip()


def canonical_agent_id(
    agent_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic agent id from name + schema version."""
    normalized = normalize_agent_name(agent_name)
    if not normalized:
        raise AgentIdentityError(
            "Agent name is required for agent_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{AGENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def agent_identity(
    agent_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> AgentIdentity:
    """Compute the deterministic identity bundle for an agent."""
    return AgentIdentity(
        agent_id=canonical_agent_id(agent_name, schema_version=schema_version),
        agent_name=normalize_agent_name(agent_name),
    )
