"""ERIE Delegation Domain.

The Delegation Domain models the semantic transfer of responsibility between
runtime participants. A Delegation answers one question:

  Which runtime participant is responsible for which semantic responsibility?

Delegation assigns responsibility. It does not execute work, does not schedule
work, and does not orchestrate work. A Delegation references one assigning
Agent or Specialist, one receiving Agent or Specialist, and one delegated
engine object. Delegation owns references only.

Delegations reference the runtime and engine domains (runtime, agent,
specialist, session, objective, workflow, decision, strategy, capability) but
own none of them.

Identity is deterministic: delegation_id = "delegation_" + sha256(source_id +
"|" + target_id + "|" + assignment_reference + "|" + schema_version)[:16]. No
UUIDs, no timestamps, no runtime state, no randomness.

Delegations consume the Runtime. They do not redefine it. The Delegation layer
introduces no prompts, model providers, orchestration, scheduling, messaging,
queues, workers, HTTP, or storage.

Architecture:
  - ``erie.delegation`` (this package) — Delegation Domain implementation:
    immutable delegation models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.delegation.contracts import (
    DelegationIdentityProvider,
    DelegationRegistry,
    DelegationRepository,
    DelegationValidator,
    canonical_delegation_id,
    create_delegation_between,
    get_delegation,
    is_delegation_id,
    upsert_delegation,
)
from erie.delegation.exceptions import (
    DelegationCompositionError,
    DelegationError,
    DelegationIdentityError,
    DelegationNotFoundError,
    DelegationValidationError,
)
from erie.delegation.identity import (
    AGENT_PREFIX,
    DELEGATION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    SPECIALIST_PREFIX,
    DelegationIdentity,
    delegation_identity,
    is_participant_id,
    normalize_participant_id,
)
from erie.delegation.lifecycle import (
    accept,
    append_chain,
    complete,
    create_delegation,
    create_identity,
    decline,
    derive_summary,
    validate,
    withdraw,
)
from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationAssignmentKind,
    DelegationChain,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)
from erie.delegation.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_delegation,
    validate_delegation_assignment,
    validate_delegation_chain,
    validate_delegation_identity,
    validate_delegation_policy,
    validate_delegation_state,
    validate_delegation_summary,
)

__all__ = [
    # Identity
    "DELEGATION_PREFIX",
    "AGENT_PREFIX",
    "SPECIALIST_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "DelegationIdentity",
    "canonical_delegation_id",
    "delegation_identity",
    "normalize_participant_id",
    "is_participant_id",
    "is_delegation_id",
    # Models
    "Delegation",
    "DelegationAssignment",
    "DelegationAssignmentKind",
    "DelegationChain",
    "DelegationPolicy",
    "DelegationState",
    "DelegationSummary",
    # Lifecycle
    "create_delegation",
    "create_identity",
    "accept",
    "decline",
    "withdraw",
    "complete",
    "append_chain",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_delegation",
    "validate_delegation_identity",
    "validate_delegation_assignment",
    "validate_delegation_chain",
    "validate_delegation_policy",
    "validate_delegation_state",
    "validate_delegation_summary",
    "compute_summary",
    # Contracts
    "DelegationRegistry",
    "DelegationRepository",
    "DelegationValidator",
    "DelegationIdentityProvider",
    "create_delegation_between",
    "get_delegation",
    "upsert_delegation",
    # Exceptions
    "DelegationError",
    "DelegationValidationError",
    "DelegationIdentityError",
    "DelegationCompositionError",
    "DelegationNotFoundError",
]
