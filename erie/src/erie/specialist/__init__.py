"""ERIE Specialist Domain.

The Specialist Domain models specialized runtime Agents. A Specialist is an
Agent with a declared area of expertise. It references exactly one Agent and
never duplicates Agent state. It does not introduce new engine semantics, does
not execute work — it describes specialization only.

Specialists reference the runtime and engine domains (agent, runtime,
capability, session, context, objective, workflow, decision, investigation)
but own none of them.

Identity is deterministic: specialist_id = "specialist_" + sha256(agent_id +
"|" + profile + "|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime
state, no randomness.

Specialists consume the Runtime. They do not redefine it. The Specialist layer
introduces no prompts, model providers, orchestration, delegation, scheduling,
messaging, queues, workers, HTTP, or storage.

Architecture:
  - ``erie.specialist`` (this package) — Specialist Domain implementation:
    immutable specialist models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.specialist.contracts import (
    SpecialistIdentityProvider,
    SpecialistRegistry,
    SpecialistRepository,
    SpecialistValidator,
    canonical_specialist_id,
    create_specialist_for_agent,
    get_specialist,
    is_specialist_id,
    upsert_specialist,
)
from erie.specialist.exceptions import (
    SpecialistCompositionError,
    SpecialistError,
    SpecialistIdentityError,
    SpecialistNotFoundError,
    SpecialistValidationError,
)
from erie.specialist.identity import (
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    SPECIALIST_PREFIX,
    SpecialistIdentity,
    normalize_agent_id,
    specialist_identity,
)
from erie.specialist.lifecycle import (
    add_expertise,
    assign,
    attach_agent,
    change_availability,
    create_identity,
    create_specialist,
    derive_summary,
    validate,
)
from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAssignmentKind,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistProfile,
    SpecialistSummary,
)
from erie.specialist.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_specialist,
    validate_specialist_assignment,
    validate_specialist_expertise,
    validate_specialist_identity,
    validate_specialist_summary,
)

__all__ = [
    # Identity
    "SPECIALIST_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "SpecialistIdentity",
    "canonical_specialist_id",
    "specialist_identity",
    "normalize_agent_id",
    "is_specialist_id",
    # Models
    "Specialist",
    "SpecialistProfile",
    "SpecialistAvailability",
    "SpecialistExpertise",
    "SpecialistAssignment",
    "SpecialistAssignmentKind",
    "SpecialistSummary",
    # Lifecycle
    "create_specialist",
    "create_identity",
    "attach_agent",
    "add_expertise",
    "assign",
    "change_availability",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_specialist",
    "validate_specialist_identity",
    "validate_specialist_expertise",
    "validate_specialist_assignment",
    "validate_specialist_summary",
    "compute_summary",
    # Contracts
    "SpecialistRegistry",
    "SpecialistRepository",
    "SpecialistValidator",
    "SpecialistIdentityProvider",
    "create_specialist_for_agent",
    "get_specialist",
    "upsert_specialist",
    # Exceptions
    "SpecialistError",
    "SpecialistValidationError",
    "SpecialistIdentityError",
    "SpecialistCompositionError",
    "SpecialistNotFoundError",
]
