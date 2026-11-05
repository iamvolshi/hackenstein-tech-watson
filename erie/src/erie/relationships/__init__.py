"""ERIE relationships domain.

Pure-Python, deterministic, storage-agnostic relationship domain. All identity
is content-addressed from endpoints + type + direction — no UUIDs, no
timestamps, no Firestore ids participate in identity.
"""

from __future__ import annotations

from erie.relationships.contracts import (
    IRelationshipStore,
    RelationshipIdentityProvider,
    RelationshipRepository,
    RelationshipValidator,
    dedup_canonical_relationship,
    find_canonical_relationship,
    get_relationship_by_id,
    insert_canonical_relationship,
    insert_relationship,
    is_canonical_id,
    is_relationship_id,
    resolve_canonical_relationship,
    upsert_canonical_relationship,
    upsert_relationship,
)
from erie.relationships.exceptions import (
    CanonicalConflictError,
    CanonicalizationError,
    InvalidEndpointError,
    InvalidRelationshipError,
    ProvenanceError,
    RelationshipConflictError,
    RelationshipError,
    RelationshipIdentityError,
    RelationshipNotFoundError,
    RelationshipValidationError,
)
from erie.relationships.identity import (
    IDENTITY_HASH_LENGTH,
    canonical_relationship_id,
    is_endpoint_stable,
    is_valid_relationship_type,
    normalize_endpoint_id,
    register_relationship_type,
    relationship_id,
    relationship_identity,
)
from erie.relationships.lifecycle import (
    attach_evidence,
    attach_provenance,
    canonicalize_relationship,
    create_relationship,
    create_relationship_identity,
    reverse_relationship,
    update_confidence,
)
from erie.relationships.models import (
    CanonicalRelationship,
    ChainEntry,
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipEvidence,
    RelationshipIdentity,
    RelationshipProvenance,
    RelationshipStrength,
    RelationshipType,
)
from erie.relationships.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_relationship,
    validate_endpoint,
    validate_relationship,
    validate_relationship_provenance,
)

__all__ = [
    # Contracts
    "IRelationshipStore",
    "RelationshipIdentityProvider",
    "RelationshipRepository",
    "RelationshipValidator",
    "dedup_canonical_relationship",
    "find_canonical_relationship",
    "get_relationship_by_id",
    "insert_canonical_relationship",
    "insert_relationship",
    "is_canonical_id",
    "is_relationship_id",
    "resolve_canonical_relationship",
    "upsert_canonical_relationship",
    "upsert_relationship",
    # Exceptions
    "CanonicalizationError",
    "CanonicalConflictError",
    "InvalidEndpointError",
    "InvalidRelationshipError",
    "ProvenanceError",
    "RelationshipConflictError",
    "RelationshipError",
    "RelationshipIdentityError",
    "RelationshipNotFoundError",
    "RelationshipValidationError",
    # Identity
    "IDENTITY_HASH_LENGTH",
    "canonical_relationship_id",
    "is_endpoint_stable",
    "is_valid_relationship_type",
    "normalize_endpoint_id",
    "register_relationship_type",
    "relationship_id",
    "relationship_identity",
    # Lifecycle
    "attach_evidence",
    "attach_provenance",
    "canonicalize_relationship",
    "create_relationship",
    "create_relationship_identity",
    "reverse_relationship",
    "update_confidence",
    # Models
    "CanonicalRelationship",
    "ChainEntry",
    "EndpointRef",
    "Relationship",
    "RelationshipConfidence",
    "RelationshipDirection",
    "RelationshipEvidence",
    "RelationshipIdentity",
    "RelationshipProvenance",
    "RelationshipStrength",
    "RelationshipType",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_canonical_relationship",
    "validate_endpoint",
    "validate_relationship",
    "validate_relationship_provenance",
]
