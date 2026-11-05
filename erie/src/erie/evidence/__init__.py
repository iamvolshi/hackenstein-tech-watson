"""ERIE Evidence Domain.

The canonical, storage-agnostic evidence layer for all ERIE workflows. Evidence
is the fundamental unit ERIE reasons over; every conclusion remains explainable
and traceable because every evidence record carries provenance.

Architecture (ERIE owns this):
  - ``erie.api.evidence`` — public evidence *contracts* (Evidence,
    EvidenceReference, EvidenceSet, EvidenceStore). Stable surface; not
    redefined here.
  - ``erie.evidence`` (this package) — engine *domain* implementation:
    deterministic identity, immutable provenance, hash/fingerprint integrity,
    validation, canonicalization lifecycle, and abstract ports.

Identity is deterministic (sha256-derived; no UUIDs, no timestamps, no Firestore
ids). See :mod:`erie.evidence.identity` for the canonical strategy.
"""

from __future__ import annotations

from erie.api.evidence import (
    Evidence,
    EvidenceReference,
    EvidenceSet,
    EvidenceStore,
)
from erie.evidence.contracts import (
    ArtifactRepository,
    EvidenceIdentityProvider,
    EvidenceRepository,
    EvidenceValidator,
    SourceRepository,
)
from erie.evidence.exceptions import (
    CanonicalizationError,
    EvidenceError,
    EvidenceIdentityError,
    EvidenceValidationError,
    InvalidArtifactError,
)
from erie.evidence.identity import (
    artifact_id,
    canonical_id,
    canonical_id_from_hash,
    content_fingerprint,
    content_hash,
    is_source_stable,
    normalize_content,
    source_id,
)
from erie.evidence.lifecycle import (
    append_custody_event,
    attach_provenance,
    canonicalize,
    canonicalize_with_provenance,
    create_artifact,
    create_source,
)
from erie.evidence.models import (
    Artifact,
    CanonicalArtifact,
    EvidenceClass,
    EvidenceFingerprint,
    EvidenceHash,
    EvidenceSource,
    EvidenceSufficiency,
    IntegrityStatus,
)
from erie.evidence.provenance import ChainEntry, EvidenceProvenance
from erie.evidence.validation import (
    ValidationIssue,
    ValidationResult,
    validate_artifact,
    validate_canonical,
    validate_evidence,
    validate_evidence_provenance,
    validate_source,
)

__all__ = [
    # Re-exported public contracts (from erie.api.evidence).
    "Evidence",
    "EvidenceReference",
    "EvidenceSet",
    "EvidenceStore",
    # Engine domain models.
    "Artifact",
    "CanonicalArtifact",
    "ChainEntry",
    "EvidenceClass",
    "EvidenceFingerprint",
    "EvidenceHash",
    "EvidenceProvenance",
    "EvidenceSource",
    "EvidenceSufficiency",
    "IntegrityStatus",
    # Determinism / engine invariants.
    "ValidationIssue",
    "ValidationResult",
    # Identity.
    "artifact_id",
    "canonical_id",
    "canonical_id_from_hash",
    "content_fingerprint",
    "content_hash",
    "is_source_stable",
    "normalize_content",
    "source_id",
    # Lifecycle.
    "append_custody_event",
    "attach_provenance",
    "canonicalize",
    "canonicalize_with_provenance",
    "create_artifact",
    "create_source",
    # Validation.
    "validate_artifact",
    "validate_canonical",
    "validate_evidence",
    "validate_evidence_provenance",
    "validate_source",
    # Contracts (abstract ports).
    "ArtifactRepository",
    "EvidenceIdentityProvider",
    "EvidenceRepository",
    "EvidenceValidator",
    "SourceRepository",
    # Exceptions.
    "CanonicalizationError",
    "EvidenceError",
    "EvidenceIdentityError",
    "EvidenceValidationError",
    "InvalidArtifactError",
]
