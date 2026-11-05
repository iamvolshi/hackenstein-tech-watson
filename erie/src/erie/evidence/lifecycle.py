"""Evidence lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (acquired_at/occurred_at, when provided, are caller-supplied
provenance *data* and never participate in identity derivation).
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from erie.evidence.exceptions import CanonicalizationError, EvidenceValidationError
from erie.evidence.identity import (
    artifact_id,
    canonical_id_from_hash,
    content_fingerprint,
    content_hash,
    source_id,
)
from erie.evidence.models import (
    Artifact,
    CanonicalArtifact,
    EvidenceClass,
    EvidenceSource,
)
from erie.evidence.provenance import ChainEntry, EvidenceProvenance
from erie.evidence.validation import (
    validate_artifact,
    validate_canonical,
    validate_evidence_provenance,
    validate_source,
)

__all__ = [
    "create_source",
    "create_artifact",
    "canonicalize",
    "attach_provenance",
    "canonicalize_with_provenance",
    "append_custody_event",
]


def create_source(
    source_type: str,
    location: str,
    *,
    metadata: dict[str, Any] | None = None,
) -> EvidenceSource:
    """Create a deterministic :class:`EvidenceSource` (no UUIDs/timestamps)."""
    if not isinstance(source_type, str) or not source_type.strip():
        raise EvidenceValidationError("Source type must be a non-empty string.")
    if not isinstance(location, str) or not location.strip():
        raise EvidenceValidationError("Source location must be a non-empty string.")

    clean_type = source_type.strip()
    clean_location = location.strip()
    generated_id = source_id(clean_type, clean_location)
    source = EvidenceSource(
        source_id=generated_id,
        type=clean_type,
        location=clean_location,
        metadata=deepcopy(metadata or {}),
    )
    result = validate_source(source)
    if not result.valid:
        raise EvidenceValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return source


def create_artifact(
    source: EvidenceSource,
    content: str | None,
    *,
    evidence_class: EvidenceClass = EvidenceClass.SECONDARY,
    metadata: dict[str, Any] | None = None,
    acquired_at: datetime | None = None,
) -> Artifact:
    """Create a raw :class:`Artifact` with deterministic identity + integrity anchors.

    The ``artifact_id`` is derived from the source lineage and the content
    fingerprint; ``hash`` and ``fingerprint`` are computed from ``content`` and
    must verify under :func:`validate_artifact`.
    """
    if not isinstance(source, EvidenceSource):
        raise EvidenceValidationError("Artifact requires an EvidenceSource.")
    source_result = validate_source(source)
    if not source_result.valid:
        raise EvidenceValidationError(
            "Artifact source is invalid: "
            + "; ".join(issue.message for issue in source_result.issues)
        )
    if content is not None and not isinstance(content, str):
        raise EvidenceValidationError("Artifact content must be a string or None.")

    payload = content if content is not None else ""
    fingerprint = content_fingerprint(payload)
    digest = content_hash(payload)

    generated_id = artifact_id(source.source_id, fingerprint)
    artifact = Artifact(
        artifact_id=generated_id,
        source_id=source.source_id,
        content=payload,
        hash=digest,
        fingerprint=fingerprint,
        evidence_class=evidence_class,
        metadata=deepcopy(metadata or {}),
        acquired_at=acquired_at,
    )
    result = validate_artifact(artifact)
    if not result.valid:
        raise EvidenceValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return artifact


def canonicalize(
    artifact: Artifact,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> CanonicalArtifact:
    """Canonicalize an :class:`Artifact` into a :class:`CanonicalArtifact`.

    ``canonical_id`` is derived from the artifact's content hash + size so that
    identical content canonicalizes to one id across sources (CANONICAL stage,
    INGESTION_ARCHITECTURE.md:80-93). The raw content is not retained on the
    canonical record — only its integrity anchor (hash + size).

    ``exact_duplicate_of`` and ``revision_group_id`` carry optional, caller-
    asserted lineage (never used as identity).

    Raises :class:`CanonicalizationError` if the source artifact is invalid.
    """
    if artifact is None:
        raise CanonicalizationError("Cannot canonicalize a None artifact.")

    validation_result = validate_artifact(artifact)
    if not validation_result.valid:
        raise CanonicalizationError(
            "Cannot canonicalize an invalid artifact: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    canonical_id_value = canonical_id_from_hash(artifact.hash.value, artifact.hash.size)

    if is_duplicate_of == canonical_id_value:
        raise CanonicalizationError("Canonical artifact must not duplicate itself.")

    canonical = CanonicalArtifact(
        canonical_id=canonical_id_value,
        artifact_id=artifact.artifact_id,
        hash=artifact.hash,
        size=artifact.hash.size,
        evidence_class=artifact.evidence_class,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=deepcopy(dict(metadata if metadata is not None else dict(artifact.metadata))),
    )
    result = validate_canonical(canonical)
    if not result.valid:
        raise CanonicalizationError(
            "; ".join(i.message for i in result.issues)
        )
    return canonical


def attach_provenance(artifact: Artifact, provenance: EvidenceProvenance) -> Artifact:
    """Return a new :class:`Artifact` with provenance attached (immutable)."""
    artifact_result = validate_artifact(artifact)
    if not artifact_result.valid:
        raise EvidenceValidationError(
            "Cannot attach provenance to an invalid artifact: "
            + "; ".join(issue.message for issue in artifact_result.issues)
        )
    result = validate_evidence_provenance(provenance)
    if not result.valid:
        raise EvidenceValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return Artifact(
        artifact_id=artifact.artifact_id,
        source_id=artifact.source_id,
        content=artifact.content,
        hash=artifact.hash,
        fingerprint=artifact.fingerprint,
        evidence_class=artifact.evidence_class,
        metadata=deepcopy(artifact.metadata),
        acquired_at=artifact.acquired_at,
        provenance=provenance,
    )


def canonicalize_with_provenance(
    artifact: Artifact,
    provenance: EvidenceProvenance,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> CanonicalArtifact:
    """Canonicalize an artifact *with* provenance attached in one step.

    Raises :class:`EvidenceValidationError` for invalid provenance;
    :class:`CanonicalizationError` for invalid artifacts / canonicalization.
    """
    validation_result = validate_evidence_provenance(provenance)
    if not validation_result.valid:
        raise EvidenceValidationError(
            "; ".join(i.message for i in validation_result.issues)
        )
    canonical = canonicalize(
        artifact,
        is_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=metadata,
    )
    return CanonicalArtifact(
        canonical_id=canonical.canonical_id,
        artifact_id=canonical.artifact_id,
        hash=canonical.hash,
        size=canonical.size,
        evidence_class=canonical.evidence_class,
        exact_duplicate_of=canonical.exact_duplicate_of,
        revision_group_id=canonical.revision_group_id,
        metadata=deepcopy(canonical.metadata),
        provenance=provenance,
    )


def append_custody_event(
    provenance: EvidenceProvenance,
    stage: str,
    actor: str,
    *,
    description: str = "",
    occurred_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> EvidenceProvenance:
    """Return a new provenance with a chain-of-custody event appended (immutable)."""
    provenance_result = validate_evidence_provenance(provenance)
    if not provenance_result.valid:
        raise EvidenceValidationError(
            "Cannot append custody to invalid provenance: "
            + "; ".join(issue.message for issue in provenance_result.issues)
        )
    if not isinstance(stage, str) or not stage.strip():
        raise EvidenceValidationError("Custody event stage must be a non-empty string.")
    if not isinstance(actor, str) or not actor.strip():
        raise EvidenceValidationError("Custody event actor must be a non-empty string.")
    entry = ChainEntry(
        stage=stage.strip(),
        actor=actor.strip(),
        description=description,
        occurred_at=occurred_at,
        metadata=deepcopy(metadata or {}),
    )
    return EvidenceProvenance(
        origin=provenance.origin,
        acquisition_method=provenance.acquisition_method,
        parent_source_id=provenance.parent_source_id,
        parent_artifact_id=provenance.parent_artifact_id,
        transformation_lineage=provenance.transformation_lineage,
        canonical_lineage=provenance.canonical_lineage,
        chain_of_custody=(*provenance.chain_of_custody, entry),
        integrity=provenance.integrity,
        hash=provenance.hash,
        sufficiency=provenance.sufficiency,
        metadata=deepcopy(provenance.metadata),
    )
