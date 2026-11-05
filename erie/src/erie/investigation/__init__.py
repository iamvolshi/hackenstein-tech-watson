"""ERIE Investigation Domain.

The Investigation Domain composes the existing engine domains (claims,
evidence, entities, relationships, canon) into a single immutable
investigation. It is the canonical entry point for every ERIE-powered
application.

The Investigation Domain is not responsible for ingestion, orchestration,
retrieval, search, or infrastructure. It represents the complete state of an
investigation as a composition of references to the underlying semantic
domains.

Identity is deterministic (sha256-derived from investigation_id + schema
version; no UUIDs, no creation timestamps, no storage ids).

Architecture:
  - ``erie.investigation`` (this package) — engine domain implementation:
    deterministic identity, immutable composition models, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.investigation.contracts import (
    InvestigationIdentityProvider,
    InvestigationRepository,
    InvestigationValidator,
    get_investigation,
    insert_investigation,
    is_canonical_investigation_id,
    is_investigation_id,
    resolve_investigation,
    upsert_investigation,
)
from erie.investigation.exceptions import (
    InvestigationCompositionError,
    InvestigationConflictError,
    InvestigationError,
    InvestigationIdentityError,
    InvestigationNotFoundError,
    InvestigationStatisticsError,
    InvestigationValidationError,
)
from erie.investigation.identity import (
    CANONICAL_INVESTIGATION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    InvestigationIdentity,
    canonical_investigation_id,
    investigation_identity,
    normalize_investigation_id,
)
from erie.investigation.lifecycle import (
    attach_canon,
    attach_claim,
    attach_entity,
    attach_evidence,
    attach_reference,
    attach_relationship,
    canonicalize_investigation,
    create_identity,
    create_investigation,
    recalculate_statistics,
    update_summary,
    validate,
)
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationReference,
    InvestigationStatistics,
    InvestigationStatus,
    InvestigationSummary,
    ReferenceKind,
)
from erie.investigation.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_investigation,
    validate_investigation,
    validate_investigation_identity,
    validate_investigation_reference,
    validate_investigation_statistics,
    validate_investigation_summary,
)

__all__ = [
    # Identity
    "CANONICAL_INVESTIGATION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "InvestigationIdentity",
    "canonical_investigation_id",
    "investigation_identity",
    "normalize_investigation_id",
    "is_investigation_id",
    "is_canonical_investigation_id",
    # Models
    "Investigation",
    "CanonicalInvestigation",
    "InvestigationReference",
    "InvestigationStatistics",
    "InvestigationStatus",
    "InvestigationSummary",
    "ReferenceKind",
    # Lifecycle
    "attach_canon",
    "attach_claim",
    "attach_entity",
    "attach_evidence",
    "attach_reference",
    "attach_relationship",
    "canonicalize_investigation",
    "create_identity",
    "create_investigation",
    "recalculate_statistics",
    "update_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_canonical_investigation",
    "validate_investigation",
    "validate_investigation_identity",
    "validate_investigation_reference",
    "validate_investigation_statistics",
    "validate_investigation_summary",
    # Contracts
    "InvestigationRepository",
    "InvestigationValidator",
    "InvestigationIdentityProvider",
    "get_investigation",
    "insert_investigation",
    "resolve_investigation",
    "upsert_investigation",
    # Exceptions
    "InvestigationCompositionError",
    "InvestigationConflictError",
    "InvestigationError",
    "InvestigationIdentityError",
    "InvestigationNotFoundError",
    "InvestigationStatisticsError",
    "InvestigationValidationError",
]
