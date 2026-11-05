"""Evidence-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities and
hashes from content and compares them to the stored anchors (hash consistency),
and checks structural invariants (required fields, canonical references,
provenance integrity).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from erie.evidence.exceptions import EvidenceValidationError
from erie.evidence.identity import (
    artifact_id,
    canonical_id_from_hash,
    content_fingerprint,
    content_hash,
    is_source_stable,
    source_id,
)
from erie.evidence.models import (
    Artifact,
    CanonicalArtifact,
    EvidenceClass,
    EvidenceFingerprint,
    EvidenceHash,
    EvidenceSufficiency,
    EvidenceSource,
    IntegrityStatus,
)
from erie.evidence.provenance import ChainEntry, EvidenceProvenance


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an evidence object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_source(source: EvidenceSource | None) -> ValidationResult:
    """Validate identity invariants of an :class:`EvidenceSource`."""
    if source is None:
        return ValidationResult.fail(
            _issue("missing_source", "EvidenceSource must not be null.")
        )
    if not isinstance(source, EvidenceSource):
        return ValidationResult.fail(
            _issue("invalid_source", "source must be an EvidenceSource.")
        )

    issues: list[ValidationIssue] = []
    if (
        not isinstance(source.source_id, str)
        or not source.source_id.startswith("source_")
    ):
        issues.append(
            _issue(
                "invalid_source_id",
                f"source_id {source.source_id!r} must be a deterministic 'source_' id.",
            )
        )

    descriptor_is_valid = (
        isinstance(source.type, str)
        and isinstance(source.location, str)
        and is_source_stable(source.type, source.location)
    )
    if not descriptor_is_valid:
        issues.append(
            _issue(
                "missing_source_descriptor",
                "EvidenceSource must have non-empty string type and location.",
            )
        )

    # Identity consistency: only recompute from a structurally valid descriptor.
    if isinstance(source.type, str) and isinstance(source.location, str):
        expected = source_id(source.type, source.location)
        if source.source_id != expected:
            issues.append(
                _issue(
                    "source_id_mismatch",
                    f"source_id {source.source_id!r} does not match deterministic "
                    f"id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_artifact(artifact: Artifact | None) -> ValidationResult:
    """Validate an :class:`Artifact`: identity, hash, and fingerprint consistency."""
    if artifact is None:
        return ValidationResult.fail(
            _issue("missing_artifact", "Artifact must not be null.")
        )
    if not isinstance(artifact, Artifact):
        return ValidationResult.fail(
            _issue("invalid_artifact", "artifact must be an Artifact.")
        )

    issues: list[ValidationIssue] = []

    if (
        not isinstance(artifact.artifact_id, str)
        or not artifact.artifact_id.startswith("artifact_")
    ):
        issues.append(
            _issue(
                "invalid_artifact_id",
                "artifact_id must be a deterministic 'artifact_' id.",
            )
        )

    if not isinstance(artifact.source_id, str) or not artifact.source_id.strip():
        issues.append(_issue("missing_source_id", "Artifact.source_id is required."))

    if not isinstance(artifact.evidence_class, EvidenceClass):
        issues.append(
            _issue(
                "invalid_evidence_class",
                "Artifact.evidence_class must be an EvidenceClass.",
            )
        )

    if not isinstance(artifact.hash, EvidenceHash):
        issues.append(
            _issue("invalid_artifact_hash", "Artifact.hash must be an EvidenceHash.")
        )
    if not isinstance(artifact.fingerprint, EvidenceFingerprint):
        issues.append(
            _issue(
                "invalid_artifact_fingerprint",
                "Artifact.fingerprint must be an EvidenceFingerprint.",
            )
        )

    if not isinstance(artifact.content, str):
        issues.append(_issue("invalid_content", "Artifact.content must be a string."))
    else:
        expected_hash = content_hash(artifact.content)
        if artifact.hash != expected_hash:
            issues.append(
                _issue(
                    "hash_mismatch",
                    "Artifact.hash does not match content (integrity failure).",
                )
            )

        expected_fp = content_fingerprint(artifact.content)
        if artifact.fingerprint != expected_fp:
            issues.append(
                _issue(
                    "fingerprint_mismatch",
                    "Artifact.fingerprint does not match content.",
                )
            )

    # Id consistency: artifact_id must rebuild from source_id + fingerprint.
    if (
        isinstance(artifact.source_id, str)
        and artifact.source_id
        and isinstance(artifact.fingerprint, EvidenceFingerprint)
    ):
        expected_id = artifact_id(artifact.source_id, artifact.fingerprint)
        if artifact.artifact_id != expected_id:
            issues.append(
                _issue(
                    "artifact_id_mismatch",
                    f"artifact_id {artifact.artifact_id!r} does not match deterministic "
                    f"id {expected_id!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical(canonical: CanonicalArtifact | None) -> ValidationResult:
    """Validate a :class:`CanonicalArtifact`: canonical id, hash, and dedup lineage."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_artifact", "CanonicalArtifact must not be null.")
        )
    if not isinstance(canonical, CanonicalArtifact):
        return ValidationResult.fail(
            _issue("invalid_canonical_artifact", "canonical must be a CanonicalArtifact.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(canonical.evidence_class, EvidenceClass):
        issues.append(
            _issue(
                "invalid_evidence_class",
                "CanonicalArtifact.evidence_class must be an EvidenceClass.",
            )
        )

    if (
        not isinstance(canonical.canonical_id, str)
        or not canonical.canonical_id.startswith("canonical_")
    ):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'canonical_' id.",
            )
        )

    if (
        not isinstance(canonical.artifact_id, str)
        or not canonical.artifact_id.startswith("artifact_")
    ):
        issues.append(
            _issue(
                "invalid_artifact_reference",
                "CanonicalArtifact.artifact_id must be an 'artifact_' id.",
            )
        )

    # Canonical hash metadata is an integrity boundary. Check its structure
    # before using it to derive an identity, so malformed records fail as
    # validation results instead of raising attribute/type errors.
    if not isinstance(canonical.hash, EvidenceHash):
        issues.append(
            _issue(
                "invalid_canonical_hash",
                "CanonicalArtifact.hash must be an EvidenceHash.",
            )
        )
    else:
        if canonical.hash.algorithm != "sha256":
            issues.append(
                _issue(
                    "invalid_hash_algorithm",
                    "CanonicalArtifact hash algorithm must be sha256.",
                )
            )
        if not isinstance(canonical.hash.value, str) or not re.fullmatch(
            r"[0-9a-f]{64}", canonical.hash.value
        ):
            issues.append(
                _issue(
                    "invalid_hash_value",
                    "CanonicalArtifact hash must be a 64-character SHA-256 digest.",
                )
            )
        if (
            not isinstance(canonical.hash.size, int)
            or isinstance(canonical.hash.size, bool)
            or canonical.hash.size < 0
        ):
            issues.append(
                _issue(
                    "invalid_hash_size",
                    "CanonicalArtifact hash.size must be a non-negative integer.",
                )
            )

    canonical_size_is_valid = (
        isinstance(canonical.size, int)
        and not isinstance(canonical.size, bool)
        and canonical.size >= 0
    )
    if not canonical_size_is_valid:
        issues.append(
            _issue(
                "invalid_size",
                "CanonicalArtifact.size must be a non-negative integer.",
            )
        )

    # Canonical id is derived from the verified content hash + byte size.
    if (
        isinstance(canonical.hash, EvidenceHash)
        and canonical_size_is_valid
        and isinstance(canonical.hash.value, str)
        and re.fullmatch(r"[0-9a-f]{64}", canonical.hash.value)
    ):
        expected = canonical_id_from_hash(canonical.hash.value, canonical.size)
        if canonical.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {canonical.canonical_id!r} does not match deterministic "
                    f"id {expected!r}.",
                )
            )

    # Size must agree with the content hash's byte size.
    if (
        isinstance(canonical.hash, EvidenceHash)
        and canonical.size != canonical.hash.size
    ):
        issues.append(
            _issue(
                "size_mismatch",
                "CanonicalArtifact.size must match hash.size.",
            )
        )

    # No self-as-exact-duplicate.
    if canonical.exact_duplicate_of == canonical.canonical_id:
        issues.append(
            _issue(
                "self_duplicate",
                "CanonicalArtifact must not be an exact duplicate of itself.",
            )
        )

    # If declared, exact_duplicate_of must itself be a canonical id.
    if canonical.exact_duplicate_of is not None and (
        not isinstance(canonical.exact_duplicate_of, str)
        or not canonical.exact_duplicate_of.startswith("canonical_")
    ):
        issues.append(
            _issue(
                "invalid_duplicate_of",
                "exact_duplicate_of must be a 'canonical_' id.",
            )
        )

    provenance_result = validate_evidence_provenance(canonical.provenance)
    issues.extend(provenance_result.issues)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_evidence_provenance(provenance: EvidenceProvenance | None) -> ValidationResult:
    """Validate engine invariants of an :class:`EvidenceProvenance`."""
    if provenance is None:
        return ValidationResult.ok()
    if not isinstance(provenance, EvidenceProvenance):
        return ValidationResult.fail(
            _issue("invalid_provenance", "Provenance must be an EvidenceProvenance.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(provenance.integrity, IntegrityStatus):
        issues.append(
            _issue(
                "invalid_integrity_status",
                "Provenance.integrity must be an IntegrityStatus.",
            )
        )
    if not isinstance(provenance.sufficiency, EvidenceSufficiency):
        issues.append(
            _issue(
                "invalid_evidence_sufficiency",
                "Provenance.sufficiency must be an EvidenceSufficiency.",
            )
        )
    if provenance.hash is not None and not isinstance(provenance.hash, EvidenceHash):
        issues.append(
            _issue("invalid_provenance_hash", "Provenance.hash must be an EvidenceHash.")
        )

    if not isinstance(provenance.origin, str) or not provenance.origin.strip():
        issues.append(_issue("missing_origin", "Provenance.origin is required."))

    if (
        not isinstance(provenance.acquisition_method, str)
        or not provenance.acquisition_method.strip()
    ):
        issues.append(
            _issue("missing_acquisition_method", "Provenance.acquisition_method is required.")
        )

    if (
        isinstance(provenance.integrity, IntegrityStatus)
        and provenance.integrity == IntegrityStatus.VERIFIED
        and provenance.hash is None
    ):
        issues.append(
            _issue(
                "unverified_integrity",
                "Provenance.integrity is 'verified' but no hash is bound.",
            )
        )

    if not isinstance(provenance.chain_of_custody, tuple):
        issues.append(
            _issue("invalid_custody_chain", "Provenance.chain_of_custody must be a tuple.")
        )
        custody_entries: tuple[Any, ...] = ()
    else:
        custody_entries = provenance.chain_of_custody

    for i, entry in enumerate(custody_entries):
        if not isinstance(entry, ChainEntry):
            issues.append(
                _issue(
                    "invalid_custody_entry",
                    f"ChainEntry {i} must be a ChainEntry.",
                )
            )
            continue
        if not isinstance(entry.stage, str) or not entry.stage.strip():
            issues.append(
                _issue("empty_custody_stage", f"ChainEntry {i} has an empty stage.")
            )
        if not isinstance(entry.actor, str) or not entry.actor.strip():
            issues.append(
                _issue("empty_custody_actor", f"ChainEntry {i} has an empty actor.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_evidence(artifact: Artifact | None) -> ValidationResult:
    """Convenience: validate an artifact end-to-end (identity + hash + provenance)."""
    result = validate_artifact(artifact)
    if isinstance(artifact, Artifact) and artifact.provenance is not None:
        p = validate_evidence_provenance(artifact.provenance)
        issues = result.issues + p.issues
        return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
    return result


__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_source",
    "validate_artifact",
    "validate_canonical",
    "validate_evidence_provenance",
    "validate_evidence",
    "EvidenceValidationError",
]
