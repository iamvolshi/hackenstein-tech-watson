"""Relationship-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities from
endpoints + type + direction and compares them to stored ids (identity
consistency), and checks structural invariants (valid endpoints, no
self-loops unless allowed, canonical direction, provenance integrity,
confidence validity).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.relationships.identity import (
    canonical_relationship_id,
    normalize_endpoint_id,
    relationship_id,
)
from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipDirection,
    RelationshipProvenance,
    RelationshipStrength,
    is_valid_relationship_type,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_canonical_relationship",
    "validate_endpoint",
    "validate_relationship",
    "validate_relationship_provenance",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a relationship object."""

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


def validate_endpoint(ref: EndpointRef | None) -> ValidationResult:
    """Validate an :class:`EndpointRef`: non-empty type and id."""
    if ref is None:
        return ValidationResult.fail(
            _issue("missing_endpoint", "EndpointRef must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not ref.object_type or not str(ref.object_type).strip():
        issues.append(
            _issue("missing_endpoint_type", "EndpointRef.object_type is required.")
        )

    if not ref.object_id or not str(ref.object_id).strip():
        issues.append(
            _issue("missing_endpoint_id", "EndpointRef.object_id is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_relationship(
    rel: Relationship | None,
    allow_self_loop: bool = False,
) -> ValidationResult:
    """Validate a :class:`Relationship`: identity, endpoints, and invariants."""
    if rel is None:
        return ValidationResult.fail(
            _issue("missing_relationship", "Relationship must not be null.")
        )

    issues: list[ValidationIssue] = []

    # Required id prefix.
    if not rel.relationship_id or not rel.relationship_id.startswith("rel_"):
        issues.append(
            _issue("invalid_relationship_id", "relationship_id must be a deterministic 'rel_' id.")
        )

    # Endpoints must be valid.
    source_result = validate_endpoint(rel.source)
    target_result = validate_endpoint(rel.target)
    for issue in source_result.issues:
        issues.append(_issue(issue.code, f"Source: {issue.message}"))
    for issue in target_result.issues:
        issues.append(_issue(issue.code, f"Target: {issue.message}"))

    # No self-loops (source == target) for FORWARD relationships, unless allowed.
    if not allow_self_loop and (
        rel.direction == RelationshipDirection.FORWARD
        and rel.source.object_type == rel.target.object_type
        and normalize_endpoint_id(rel.source.object_id) == normalize_endpoint_id(rel.target.object_id)
    ):
        issues.append(
            _issue(
                "self_loop",
                "Relationship source and target must differ (self-loop).",
            )
        )

    # Identity consistency: relationship_id must rebuild from endpoints + type + dir.
    if source_result.valid and target_result.valid:
        try:
            expected_id = relationship_id(rel.source, rel.target, rel.type, rel.direction)
            if rel.relationship_id != expected_id:
                issues.append(
                    _issue(
                        "relationship_id_mismatch",
                        f"relationship_id {rel.relationship_id!r} does not match "
                        f"deterministic id {expected_id!r}.",
                    )
                )
        except (ValueError, AttributeError, TypeError):
            # Type or direction is invalid; identity cannot be recomputed —
            # the dedicated type/direction checks below report it.
            pass

    # Confidence validity on evidence (if present).
    if rel.evidence is not None:
        if rel.evidence.weight < 0.0 or rel.evidence.weight > 1.0:
            issues.append(
                _issue("weight_out_of_range", "RelationshipEvidence.weight must be in [0, 1].")
            )

    # Confidence bounds on RelationshipConfidence (if present).
    if rel.confidence is not None:
        if rel.confidence.level < 0.0 or rel.confidence.level > 1.0:
            issues.append(
                _issue("confidence_level_out_of_range", "RelationshipConfidence.level must be in [0, 1].")
            )
        if rel.confidence.weight < 0.0 or rel.confidence.weight > 1.0:
            issues.append(
                _issue("confidence_weight_out_of_range", "RelationshipConfidence.weight must be in [0, 1].")
            )

    # Direction validity.
    if not isinstance(rel.direction, RelationshipDirection):
        issues.append(
            _issue("invalid_direction", f"Unknown relationship direction {rel.direction!r}.")
        )

    # Type validity (built-in enum OR registered extension).
    if not is_valid_relationship_type(rel.type):
        issues.append(
            _issue("invalid_type", f"Unknown relationship type {rel.type!r}.")
        )

    # Strength validity.
    if not isinstance(rel.strength, RelationshipStrength):
        issues.append(
            _issue("invalid_strength", f"Unknown relationship strength {rel.strength!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical_relationship(
    canonical: CanonicalRelationship | None,
) -> ValidationResult:
    """Validate a :class:`CanonicalRelationship`: canonical id, dedup lineage."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_relationship", "CanonicalRelationship must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not canonical.canonical_id or not canonical.canonical_id.startswith("canonical_rel_"):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'canonical_rel_' id.",
            )
        )

    # Canonical id is derived from endpoints + type + direction.
    source_result = validate_endpoint(canonical.source)
    target_result = validate_endpoint(canonical.target)
    if source_result.valid and target_result.valid:
        try:
            expected = canonical_relationship_id(
                canonical.source, canonical.target, canonical.type, canonical.direction
            )
            if canonical.canonical_id != expected:
                issues.append(
                    _issue(
                        "canonical_id_mismatch",
                        f"canonical_id {canonical.canonical_id!r} does not match "
                        f"deterministic id {expected!r}.",
                    )
                )
        except (ValueError, AttributeError, TypeError):
            # Type or direction invalid; reported by dedicated checks below.
            pass

    # entity_id must be a valid rel_ id.
    if not canonical.relationship_id or not canonical.relationship_id.startswith("rel_"):
        issues.append(
            _issue("invalid_relationship_id", "relationship_id must be a deterministic 'rel_' id.")
        )

    # Type validity (built-in enum OR registered extension).
    if not is_valid_relationship_type(canonical.type):
        issues.append(
            _issue("invalid_type", f"Unknown relationship type {canonical.type!r}.")
        )

    # No self-as-exact-duplicate.
    if canonical.exact_duplicate_of == canonical.canonical_id:
        issues.append(
            _issue("self_duplicate", "CanonicalRelationship must not duplicate itself.")
        )

    # If declared, exact_duplicate_of must itself be a canonical id.
    if canonical.exact_duplicate_of is not None and not canonical.exact_duplicate_of.startswith(
        "canonical_rel_"
    ):
        issues.append(
            _issue("invalid_duplicate_of", "exact_duplicate_of must be a 'canonical_rel_' id.")
        )

    # No self-loop for FORWARD.
    if (
        canonical.direction == RelationshipDirection.FORWARD
        and canonical.source.object_type == canonical.target.object_type
        and normalize_endpoint_id(canonical.source.object_id) == normalize_endpoint_id(canonical.target.object_id)
    ):
        issues.append(
            _issue("self_loop", "Canonical relationship source and target must differ.")
        )

    # Confidence bounds on CanonicalRelationship.confidence (if present).
    if canonical.confidence is not None:
        if canonical.confidence.level < 0.0 or canonical.confidence.level > 1.0:
            issues.append(
                _issue("confidence_level_out_of_range", "RelationshipConfidence.level must be in [0, 1].")
            )
        if canonical.confidence.weight < 0.0 or canonical.confidence.weight > 1.0:
            issues.append(
                _issue("confidence_weight_out_of_range", "RelationshipConfidence.weight must be in [0, 1].")
            )

    # Evidence weight bounds (if present).
    if canonical.evidence is not None:
        if canonical.evidence.weight < 0.0 or canonical.evidence.weight > 1.0:
            issues.append(
                _issue("weight_out_of_range", "RelationshipEvidence.weight must be in [0, 1].")
            )

    # Direction validity.
    if not isinstance(canonical.direction, RelationshipDirection):
        issues.append(
            _issue("invalid_direction", f"Unknown relationship direction {canonical.direction!r}.")
        )

    # Strength validity.
    if not isinstance(canonical.strength, RelationshipStrength):
        issues.append(
            _issue("invalid_strength", f"Unknown relationship strength {canonical.strength!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_relationship_provenance(
    provenance: RelationshipProvenance | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`RelationshipProvenance`."""
    if provenance is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not provenance.origin or not str(provenance.origin).strip():
        issues.append(_issue("missing_origin", "Provenance.origin is required."))

    if not provenance.creator or not str(provenance.creator).strip():
        issues.append(_issue("missing_creator", "Provenance.creator is required."))

    if provenance.confidence < 0.0 or provenance.confidence > 1.0:
        issues.append(
            _issue("confidence_out_of_range", "Provenance.confidence must be in [0, 1].")
        )

    for i, entry in enumerate(provenance.derivation_chain):
        if not entry or not str(entry).strip():
            issues.append(
                _issue("empty_derivation_ref", f"Derivation chain entry {i} is empty.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
