"""ERIE Governance Domain.

The Governance Domain models the semantic rules that govern runtime behavior.
A Governance aggregate represents the semantic governance model for a runtime.
Governance answers one question:

  What semantic rules govern runtime behavior?

Governance defines policy. It never enforces policy, never executes policy, and
never performs authorization — it models governance only. A Governance
references a Runtime, a Session, a Capability, and Policies. Governance owns
references only.

Governances reference the runtime and engine domains (runtime, agent,
specialist, delegation, messaging, orchestration, session, capability) but own
none of them.

Identity is deterministic: governance_id = "governance_" + sha256(runtime_id +
"|" + policy_name + "|" + schema_version)[:16]. No UUIDs, no timestamps, no
runtime state, no randomness.

Governances consume the Runtime. They do not redefine it. The Governance layer
introduces no RBAC, IAM, ACLs, authentication, authorization, OAuth, JWT, API
keys, permissions engines, HTTP, or storage.

Architecture:
  - ``erie.governance`` (this package) — Governance Domain implementation:
    immutable governance models, deterministic identity, validation, lifecycle
    operations, and abstract ports.
"""

from __future__ import annotations

from erie.governance.contracts import (
    GovernanceIdentityProvider,
    GovernanceRegistry,
    GovernanceRepository,
    GovernanceValidator,
    canonical_governance_id,
    create_governance_for_runtime,
    get_governance,
    is_governance_id,
    upsert_governance,
)
from erie.governance.exceptions import (
    GovernanceCompositionError,
    GovernanceError,
    GovernanceIdentityError,
    GovernanceNotFoundError,
    GovernanceValidationError,
)
from erie.governance.identity import (
    CAPABILITY_PREFIX,
    GOVERNANCE_PREFIX,
    IDENTITY_HASH_LENGTH,
    RUNTIME_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    SESSION_PREFIX,
    GovernanceIdentity,
    is_capability_id,
    is_runtime_id,
    is_session_id,
    normalize_policy_name,
    normalize_runtime_id,
)
from erie.governance.lifecycle import (
    add_policy,
    add_rule,
    change_state,
    create_governance,
    create_identity,
    derive_summary,
    record_decision,
    validate,
)
from erie.governance.models import (
    Governance,
    GovernanceDecision,
    GovernanceDecisionKind,
    GovernancePolicy,
    GovernanceRule,
    GovernanceRuleKind,
    GovernanceScope,
    GovernanceState,
    GovernanceSummary,
)
from erie.governance.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_governance,
    validate_governance_decision,
    validate_governance_identity,
    validate_governance_policy,
    validate_governance_rule,
    validate_governance_state,
    validate_governance_summary,
)

__all__ = [
    # Identity
    "GOVERNANCE_PREFIX",
    "RUNTIME_PREFIX",
    "SESSION_PREFIX",
    "CAPABILITY_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "GovernanceIdentity",
    "canonical_governance_id",
    "is_governance_id",
    "normalize_runtime_id",
    "normalize_policy_name",
    "is_runtime_id",
    "is_session_id",
    "is_capability_id",
    # Models
    "Governance",
    "GovernanceRule",
    "GovernanceRuleKind",
    "GovernanceScope",
    "GovernanceDecision",
    "GovernanceDecisionKind",
    "GovernancePolicy",
    "GovernanceState",
    "GovernanceSummary",
    # Lifecycle
    "create_governance",
    "create_identity",
    "add_rule",
    "add_policy",
    "record_decision",
    "change_state",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_governance",
    "validate_governance_identity",
    "validate_governance_rule",
    "validate_governance_policy",
    "validate_governance_decision",
    "validate_governance_state",
    "validate_governance_summary",
    "compute_summary",
    # Contracts
    "GovernanceRegistry",
    "GovernanceRepository",
    "GovernanceValidator",
    "GovernanceIdentityProvider",
    "create_governance_for_runtime",
    "get_governance",
    "upsert_governance",
    # Exceptions
    "GovernanceError",
    "GovernanceValidationError",
    "GovernanceIdentityError",
    "GovernanceCompositionError",
    "GovernanceNotFoundError",
]
