"""ERIE Capability Domain.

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

Identity is deterministic: capability_id = "capability_" + sha256(capability_name
+ "|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no
storage ids.

Capability describes the engine — it never operates the engine. It introduces
no plugin systems, runtime discovery, execution, orchestration, scheduling,
agents, HTTP, storage, or application logic.

Architecture:
  - ``erie.capability`` (this package) — engine domain implementation:
    immutable capability models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.capability.contracts import (
    CapabilityEngine,
    CapabilityIdentityProvider,
    CapabilityRepository,
    CapabilityValidator,
    canonical_capability_id,
    create_capability_for_kind,
    get_capability,
    is_capability_id,
    upsert_capability,
)
from erie.capability.exceptions import (
    CapabilityCompositionError,
    CapabilityError,
    CapabilityIdentityError,
    CapabilityNotFoundError,
    CapabilityValidationError,
)
from erie.capability.identity import (
    CAPABILITY_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    CapabilityIdentity,
    capability_identity,
    normalize_capability_name,
)
from erie.capability.lifecycle import (
    add_constraint,
    add_dependency,
    add_input,
    add_output,
    create_capability,
    create_identity,
    derive_summary,
    validate,
)
from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityConstraintKind,
    CapabilityDependency,
    CapabilityDependencyKind,
    CapabilityInput,
    CapabilityKind,
    CapabilityObjectKind,
    CapabilityOutput,
    CapabilitySummary,
)
from erie.capability.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_capability,
    validate_capability_constraint,
    validate_capability_dependency,
    validate_capability_identity,
    validate_capability_input,
    validate_capability_output,
    validate_capability_summary,
)

__all__ = [
    # Identity
    "CAPABILITY_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "CapabilityIdentity",
    "canonical_capability_id",
    "capability_identity",
    "normalize_capability_name",
    "is_capability_id",
    # Models
    "Capability",
    "CapabilityKind",
    "CapabilityObjectKind",
    "CapabilityInput",
    "CapabilityOutput",
    "CapabilityConstraint",
    "CapabilityConstraintKind",
    "CapabilityDependency",
    "CapabilityDependencyKind",
    "CapabilitySummary",
    # Lifecycle
    "create_capability",
    "create_identity",
    "add_input",
    "add_output",
    "add_dependency",
    "add_constraint",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_capability",
    "validate_capability_identity",
    "validate_capability_input",
    "validate_capability_output",
    "validate_capability_constraint",
    "validate_capability_dependency",
    "validate_capability_summary",
    "compute_summary",
    # Contracts
    "CapabilityEngine",
    "CapabilityRepository",
    "CapabilityValidator",
    "CapabilityIdentityProvider",
    "create_capability_for_kind",
    "get_capability",
    "upsert_capability",
    # Exceptions
    "CapabilityError",
    "CapabilityValidationError",
    "CapabilityIdentityError",
    "CapabilityCompositionError",
    "CapabilityNotFoundError",
]
