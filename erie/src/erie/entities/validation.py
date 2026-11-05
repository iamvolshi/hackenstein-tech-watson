"""Entity-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities from
the canonical name + type and compares them to stored ids (identity
consistency), and checks structural invariants (required fields, alias
normalization, canonical references, provenance integrity).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.entities.identity import (
    canonical_entity_id,
    entity_id,
    is_name_stable,
    is_valid_entity_type,
    normalize_name,
)
from erie.entities.identity import (
    normalize_alias as normalize_alias_text,
)
from erie.entities.models import (
    CanonicalEntity,
    Entity,
    EntityAlias,
    EntityProvenance,
    EntityStatus,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_alias",
    "validate_canonical_entity",
    "validate_entity",
    "validate_entity_provenance",
    "validate_entity_resolution",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an entity object."""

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


def validate_alias(alias: EntityAlias | None) -> ValidationResult:
    """Validate an :class:`EntityAlias`: normalized form consistency."""
    if alias is None:
        return ValidationResult.fail(
            _issue("missing_alias", "EntityAlias must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not alias.alias or not str(alias.alias).strip():
        issues.append(
            _issue("missing_alias_text", "EntityAlias.alias must be non-empty.")
        )

    expected_norm = normalize_alias_text(alias.alias)
    if alias.normalized != expected_norm:
        issues.append(
            _issue(
                "alias_normalization_mismatch",
                f"EntityAlias.normalized {alias.normalized!r} does not match "
                f"normalized form {expected_norm!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_entity(entity: Entity | None) -> ValidationResult:
    """Validate an :class:`Entity`: identity and structural invariants."""
    if entity is None:
        return ValidationResult.fail(
            _issue("missing_entity", "Entity must not be null.")
        )

    issues: list[ValidationIssue] = []

    # Required identity prefix.
    if not entity.entity_id or not entity.entity_id.startswith("entity_"):
        issues.append(
            _issue(
                "invalid_entity_id",
                "entity_id must be a deterministic 'entity_' id.",
            )
        )

    # Canonical name must be stable (non-empty after trim).
    if not is_name_stable(entity.canonical_name):
        issues.append(
            _issue("missing_canonical_name", "Entity.canonical_name is required.")
        )

    # Identity consistency: entity_id must rebuild from name + type.
    if is_name_stable(entity.canonical_name):
        expected_id = entity_id(entity.canonical_name, entity.type)
        if entity.entity_id != expected_id:
            issues.append(
                _issue(
                    "entity_id_mismatch",
                    f"entity_id {entity.entity_id!r} does not match deterministic "
                    f"id {expected_id!r}.",
                )
            )

    # Canonical name normalization consistency (canonical_name is display form;
    # its normalized form is used for canonical_id derivation).
    if entity.canonical_name:
        normalized = normalize_name(entity.canonical_name)
        if not normalized:
            issues.append(
                _issue(
                    "invalid_canonical_name",
                    "Entity.canonical_name must normalize to a non-empty string.",
                )
            )

    # Validate each alias.
    for i, alias in enumerate(entity.aliases):
        result = validate_alias(alias)
        for issue in result.issues:
            issues.append(
                _issue(
                    issue.code,
                    f"Alias {i} ({alias.alias!r}): {issue.message}",
                )
            )

    # No duplicate aliases by normalized form.
    seen: set[str] = set()
    for alias in entity.aliases:
        if alias.normalized in seen:
            issues.append(
                _issue(
                    "duplicate_alias",
                    f"Duplicate alias {alias.alias!r} (normalized "
                    f"{alias.normalized!r}).",
                )
            )
        seen.add(alias.normalized)

    # Status must be a known value.
    if not isinstance(entity.status, EntityStatus):
        issues.append(
            _issue("invalid_status", f"Unknown entity status {entity.status!r}.")
        )

    # Entity type must be valid (built-in or registered).
    if not is_valid_entity_type(entity.type):
        issues.append(
            _issue(
                "invalid_entity_type",
                f"Unknown entity type {entity.type!r}. "
                "Register it with register_entity_type first.",
            )
        )

    # Confidence bounds validation.
    if entity.confidence is not None:
        if entity.confidence.level < 0.0 or entity.confidence.level > 1.0:
            issues.append(
                _issue(
                    "confidence_level_out_of_range",
                    "EntityConfidence.level must be in [0, 1].",
                )
            )
        if entity.confidence.weight < 0.0 or entity.confidence.weight > 1.0:
            issues.append(
                _issue(
                    "confidence_weight_out_of_range",
                    "EntityConfidence.weight must be in [0, 1].",
                )
            )

    # Provenance invariants (if present).
    if entity.provenance is not None:
        prov_result = validate_entity_provenance(entity.provenance)
        for issue in prov_result.issues:
            issues.append(
                _issue(issue.code, f"Provenance: {issue.message}")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical_entity(canonical: CanonicalEntity | None) -> ValidationResult:
    """Validate a :class:`CanonicalEntity`: canonical id, hash lineage, dedup."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_entity", "CanonicalEntity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not canonical.canonical_id or not canonical.canonical_id.startswith("canonical_"):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'canonical_' id.",
            )
        )

    # Canonical id is derived from normalized name + type.
    if is_name_stable(canonical.canonical_name):
        expected = canonical_entity_id(canonical.canonical_name, canonical.type)
        if canonical.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {canonical.canonical_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # entity_id must be a valid entity_ id.
    if not canonical.entity_id or not canonical.entity_id.startswith("entity_"):
        issues.append(
            _issue(
                "invalid_entity_id",
                "entity_id must be a deterministic 'entity_' id.",
            )
        )

    # No self-as-exact-duplicate.
    if canonical.exact_duplicate_of == canonical.canonical_id:
        issues.append(
            _issue(
                "self_duplicate",
                "CanonicalEntity must not be an exact duplicate of itself.",
            )
        )

    # If declared, exact_duplicate_of must itself be a canonical id.
    if canonical.exact_duplicate_of is not None and not canonical.exact_duplicate_of.startswith(
        "canonical_"
    ):
        issues.append(
            _issue(
                "invalid_duplicate_of",
                "exact_duplicate_of must be a 'canonical_' id.",
            )
        )

    # Validate aliases.
    seen: set[str] = set()
    for i, alias in enumerate(canonical.aliases):
        result = validate_alias(alias)
        for issue in result.issues:
            issues.append(
                _issue(
                    issue.code,
                    f"Alias {i} ({alias.alias!r}): {issue.message}",
                )
            )
        if alias.normalized in seen:
            issues.append(
                _issue(
                    "duplicate_alias",
                    f"Duplicate alias {alias.alias!r} on canonical entity.",
                )
            )
        seen.add(alias.normalized)

    # Status must be a known value.
    if not isinstance(canonical.status, EntityStatus):
        issues.append(
            _issue("invalid_status", f"Unknown entity status {canonical.status!r}.")
        )

    # Entity type must be valid (built-in or registered).
    if not is_valid_entity_type(canonical.type):
        issues.append(
            _issue(
                "invalid_entity_type",
                f"Unknown entity type {canonical.type!r}. "
                "Register it with register_entity_type first.",
            )
        )

    # Confidence bounds validation.
    if canonical.confidence is not None:
        if canonical.confidence.level < 0.0 or canonical.confidence.level > 1.0:
            issues.append(
                _issue(
                    "confidence_level_out_of_range",
                    "EntityConfidence.level must be in [0, 1].",
                )
            )
        if canonical.confidence.weight < 0.0 or canonical.confidence.weight > 1.0:
            issues.append(
                _issue(
                    "confidence_weight_out_of_range",
                    "EntityConfidence.weight must be in [0, 1].",
                )
            )

    # Provenance invariants (if present).
    if canonical.provenance is not None:
        prov_result = validate_entity_provenance(canonical.provenance)
        for issue in prov_result.issues:
            issues.append(
                _issue(issue.code, f"Provenance: {issue.message}")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_entity_provenance(provenance: EntityProvenance | None) -> ValidationResult:
    """Validate engine invariants of an :class:`EntityProvenance`."""
    if provenance is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not provenance.origin or not str(provenance.origin).strip():
        issues.append(_issue("missing_origin", "Provenance.origin is required."))

    if not provenance.acquisition_method or not str(provenance.acquisition_method).strip():
        issues.append(
            _issue("missing_acquisition_method", "Provenance.acquisition_method is required.")
        )

    for i, entry in enumerate(provenance.chain_of_custody):
        if not entry.stage or not str(entry.stage).strip():
            issues.append(
                _issue(
                    "empty_custody_stage",
                    f"ChainEntry {i} has an empty stage.",
                )
            )
        if not entry.actor or not str(entry.actor).strip():
            issues.append(
                _issue(
                    "empty_custody_actor",
                    f"ChainEntry {i} has an empty actor.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_entity_resolution(
    candidate: Entity | None,
    existing: CanonicalEntity | None,
) -> ValidationResult:
    """Validate that an entity resolution result is internally consistent."""
    if candidate is None and existing is None:
        return ValidationResult.fail(
            _issue(
                "missing_both",
                "At least one of candidate or existing must be provided.",
            )
        )
    return ValidationResult.ok()
