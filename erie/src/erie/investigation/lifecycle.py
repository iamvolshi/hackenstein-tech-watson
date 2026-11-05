"""Investigation-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (caller-supplied data never participates in identity).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.investigation.exceptions import (
    InvestigationCompositionError,
    InvestigationIdentityError,
    InvestigationValidationError,
)
from erie.investigation.identity import (
    canonical_investigation_id as _canonical_investigation_id,
)
from erie.investigation.identity import (
    normalize_investigation_id,
)
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationIdentity,
    InvestigationReference,
    InvestigationStatistics,
    InvestigationSummary,
    ReferenceKind,
)
from erie.investigation.validation import (
    validate_canonical_investigation,
    validate_investigation,
    validate_investigation_reference,
)

__all__ = [
    "create_investigation",
    "create_identity",
    "attach_reference",
    "attach_evidence",
    "attach_claim",
    "attach_entity",
    "attach_relationship",
    "attach_canon",
    "update_summary",
    "recalculate_statistics",
    "canonicalize_investigation",
    "validate",
]


def create_identity(
    investigation_id: str,
    *,
    schema_version: int = 1,
) -> tuple[str, str]:
    """Compute the deterministic identity for an investigation.

    Returns ``(investigation_id, canonical_id)``.
    Raises :class:`InvestigationIdentityError` if the id is not stable.
    """
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise InvestigationIdentityError(
            "Investigation id is required for identity derivation."
        )
    cid = _canonical_investigation_id(investigation_id, schema_version=schema_version)
    return normalized, cid


def _rebuild_investigation(
    investigation: Investigation,
    **overrides: Any,
) -> Investigation:
    """Return a new Investigation with selected fields overridden (immutable rebuild)."""
    return Investigation(
        investigation_id=overrides.get("investigation_id", investigation.investigation_id),
        canonical_id=overrides.get("canonical_id", investigation.canonical_id),
        references=overrides.get("references", investigation.references),
        statistics=overrides.get("statistics", investigation.statistics),
        summary=overrides.get("summary", investigation.summary),
        metadata=deepcopy(overrides.get("metadata", investigation.metadata)),
        schema_version=overrides.get("schema_version", investigation.schema_version),
    )


def create_investigation(
    investigation_id: str,
    *,
    references: tuple[InvestigationReference, ...] | None = None,
    summary: InvestigationSummary | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Investigation:
    """Create a deterministic :class:`Investigation`.

    ``investigation_id`` must be non-empty after normalization. ``canonical_id``
    is derived from the normalized id + schema version (never a UUID, timestamp,
    or storage id).
    """
    if not normalize_investigation_id(investigation_id):
        raise InvestigationValidationError("Investigation id is required.")

    iid, cid = create_identity(investigation_id, schema_version=schema_version)

    refs = tuple(references) if references is not None else ()

    investigation = Investigation(
        investigation_id=iid,
        canonical_id=cid,
        references=refs,
        statistics=_compute_statistics(refs),
        summary=summary or InvestigationSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    result = validate_investigation(investigation)
    if not result.valid:
        raise InvestigationValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return investigation


def _compute_statistics(
    references: tuple[InvestigationReference, ...],
) -> InvestigationStatistics:
    """Compute investigation statistics from references."""
    counts: dict[ReferenceKind, int] = {
        ReferenceKind.EVIDENCE: 0,
        ReferenceKind.CLAIM: 0,
        ReferenceKind.ENTITY: 0,
        ReferenceKind.RELATIONSHIP: 0,
        ReferenceKind.CANON: 0,
    }
    for ref in references:
        if ref.kind in counts:
            counts[ref.kind] += 1

    return InvestigationStatistics(
        evidence_count=counts[ReferenceKind.EVIDENCE],
        claim_count=counts[ReferenceKind.CLAIM],
        entity_count=counts[ReferenceKind.ENTITY],
        relationship_count=counts[ReferenceKind.RELATIONSHIP],
        canon_event_count=counts[ReferenceKind.CANON],
        total_references=len(references),
    )


def _validate_reference(ref: InvestigationReference) -> None:
    """Validate a reference, raising on invalid input."""
    result = validate_investigation_reference(ref)
    if not result.valid:
        raise InvestigationCompositionError(
            "; ".join(i.message for i in result.issues)
        )


def attach_reference(
    investigation: Investigation,
    ref: InvestigationReference,
) -> Investigation:
    """Return a new :class:`Investigation` with a reference attached (immutable).

    Deduplicates by ``reference_id`` — if a reference with the same id already
    exists, the existing one is replaced.
    """
    _validate_reference(ref)

    new_refs: list[InvestigationReference] = []
    seen = False
    for existing_ref in investigation.references:
        if existing_ref.reference_id == ref.reference_id:
            new_refs.append(ref)
            seen = True
        else:
            new_refs.append(existing_ref)
    if not seen:
        new_refs.append(ref)

    updated = _rebuild_investigation(
        investigation,
        references=tuple(new_refs),
        statistics=_compute_statistics(tuple(new_refs)),
    )

    result = validate_investigation(updated)
    if not result.valid:
        raise InvestigationValidationError("; ".join(i.message for i in result.issues))
    return updated


def attach_evidence(
    investigation: Investigation,
    evidence_id: str,
    *,
    canonical_id: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new investigation with an evidence reference attached (immutable)."""
    ref = InvestigationReference(
        reference_id=evidence_id,
        kind=ReferenceKind.EVIDENCE,
        canonical_id=canonical_id,
        description=description,
        metadata=deepcopy(metadata or {}),
    )
    return attach_reference(investigation, ref)


def attach_claim(
    investigation: Investigation,
    claim_id: str,
    *,
    canonical_id: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new investigation with a claim reference attached (immutable)."""
    ref = InvestigationReference(
        reference_id=claim_id,
        kind=ReferenceKind.CLAIM,
        canonical_id=canonical_id,
        description=description,
        metadata=deepcopy(metadata or {}),
    )
    return attach_reference(investigation, ref)


def attach_entity(
    investigation: Investigation,
    entity_id: str,
    *,
    canonical_id: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new investigation with an entity reference attached (immutable)."""
    ref = InvestigationReference(
        reference_id=entity_id,
        kind=ReferenceKind.ENTITY,
        canonical_id=canonical_id,
        description=description,
        metadata=deepcopy(metadata or {}),
    )
    return attach_reference(investigation, ref)


def attach_relationship(
    investigation: Investigation,
    relationship_id: str,
    *,
    canonical_id: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new investigation with a relationship reference attached (immutable)."""
    ref = InvestigationReference(
        reference_id=relationship_id,
        kind=ReferenceKind.RELATIONSHIP,
        canonical_id=canonical_id,
        description=description,
        metadata=deepcopy(metadata or {}),
    )
    return attach_reference(investigation, ref)


def attach_canon(
    investigation: Investigation,
    event_id: str,
    *,
    canonical_id: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new investigation with a canon event reference attached (immutable)."""
    ref = InvestigationReference(
        reference_id=event_id,
        kind=ReferenceKind.CANON,
        canonical_id=canonical_id,
        description=description,
        metadata=deepcopy(metadata or {}),
    )
    return attach_reference(investigation, ref)


def update_summary(
    investigation: Investigation,
    *,
    title: str | None = None,
    description: str | None = None,
    status: Any = None,
    confidence: float | None = None,
    metadata: dict[str, Any] | None = None,
) -> Investigation:
    """Return a new :class:`Investigation` with an updated summary (immutable).

    Each provided field replaces the corresponding field on the existing
    summary; ``None`` means "leave unchanged".
    """
    existing = investigation.summary
    from erie.investigation.models import InvestigationStatus

    new_status = status if status is not None else existing.status
    if isinstance(new_status, str):
        try:
            new_status = InvestigationStatus(new_status)
        except ValueError:
            raise InvestigationValidationError(
                f"Invalid investigation status {new_status!r}."
            )

    new_summary = InvestigationSummary(
        title=title if title is not None else existing.title,
        description=description if description is not None else existing.description,
        status=new_status,
        confidence=confidence if confidence is not None else existing.confidence,
        version=existing.version,
        updated_at=existing.updated_at,
        metadata=deepcopy(dict(metadata) if metadata is not None else dict(existing.metadata)),
    )

    updated = _rebuild_investigation(
        investigation,
        summary=new_summary,
    )

    result = validate_investigation(updated)
    if not result.valid:
        raise InvestigationValidationError("; ".join(i.message for i in result.issues))
    return updated


def recalculate_statistics(
    investigation: Investigation,
) -> Investigation:
    """Return a new :class:`Investigation` with recalculated statistics (immutable).

    Statistics are always derived from the current set of references.
    """
    new_stats = _compute_statistics(investigation.references)
    updated = _rebuild_investigation(
        investigation,
        statistics=new_stats,
    )

    result = validate_investigation(updated)
    if not result.valid:
        raise InvestigationValidationError("; ".join(i.message for i in result.issues))
    return updated


def canonicalize_investigation(
    investigation: Investigation,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    summary: InvestigationSummary | None = None,
) -> CanonicalInvestigation:
    """Canonicalize an :class:`Investigation` into a :class:`CanonicalInvestigation`.

    The ``canonical_id`` is the same as the investigation's canonical_id
    (deterministic from investigation_id). Canonicalization adds dedup/revision
    lineage fields.
    """
    if investigation is None:
        raise InvestigationCompositionError("Cannot canonicalize a None investigation.")

    validation_result = validate_investigation(investigation)
    if not validation_result.valid:
        raise InvestigationCompositionError(
            "Cannot canonicalize an invalid investigation: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    if is_duplicate_of == investigation.canonical_id:
        raise InvestigationCompositionError(
            "Canonical investigation must not be an exact duplicate of itself."
        )

    if (
        is_duplicate_of is not None
        and not is_duplicate_of.startswith("investigation_")
    ):
        raise InvestigationCompositionError(
            "is_duplicate_of must be an 'investigation_' id."
        )

    merged_metadata = deepcopy(dict(metadata) if metadata is not None else dict(investigation.metadata))

    canonical = CanonicalInvestigation(
        canonical_id=investigation.canonical_id,
        investigation_id=investigation.investigation_id,
        references=investigation.references,
        statistics=investigation.statistics,
        summary=summary or investigation.summary,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=merged_metadata,
        schema_version=investigation.schema_version,
    )

    result = validate_canonical_investigation(canonical)
    if not result.valid:
        raise InvestigationValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return canonical


def validate(
    obj: Investigation | CanonicalInvestigation | InvestigationSummary | InvestigationStatistics | None,
) -> Any:
    """Validate an investigation object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.investigation.validation import (
        ValidationIssue,
        ValidationResult,
        validate_investigation_identity,
    )
    from erie.investigation.validation import (
        validate_investigation_statistics as _validate_stats,
    )
    from erie.investigation.validation import (
        validate_investigation_summary as _validate_summary,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, CanonicalInvestigation):
        return validate_canonical_investigation(obj)
    if isinstance(obj, Investigation):
        return validate_investigation(obj)
    if isinstance(obj, InvestigationSummary):
        return _validate_summary(obj)
    if isinstance(obj, InvestigationStatistics):
        return _validate_stats(obj)
    if isinstance(obj, InvestigationIdentity):
        return validate_investigation_identity(obj)
    return ValidationResult.ok()
