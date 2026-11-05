"""Canon-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (any caller-supplied timestamps on provenance data never
participate in identity derivation).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.canon.exceptions import (
    CanonError,
    CanonIdentityError,
    CanonMergeError,
    CanonSplitError,
    CanonValidationError,
)
from erie.canon.identity import (
    canonical_event_id as _canonical_event_id,
)
from erie.canon.identity import (
    event_id as _event_id,
)
from erie.canon.identity import (
    normalize_description,
)
from erie.canon.models import (
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonProvenance,
    EventReference,
    TemporalReference,
    TimeSpan,
    is_valid_canon_event_type,
)
from erie.canon.ordering import (
    OrderDirection,
    OrderingResult,
)
from erie.canon.ordering import (
    order_events as _order_events,
)
from erie.canon.ordering import (
    sort_canon as _sort_canon,
)
from erie.canon.validation import (
    validate_canon_event,
    validate_canon_provenance,
    validate_canonical_canon_event,
)

__all__ = [
    "create_event",
    "create_identity",
    "canonicalize_canon_event",
    "merge_events",
    "split_event",
    "update_confidence",
    "attach_provenance",
    "sort_canon",
    "order_events",
    "validate",
]


def create_identity(
    event_type: str,
    description: str,
    ts: TemporalReference | None,
) -> tuple[str, str]:
    """Compute the deterministic ``event_id`` and ``canonical_id`` for an event.

    Raises :class:`CanonIdentityError` if the description is not stable
    (empty after normalization) or the type is unknown.
    """
    if not normalize_description(description):
        raise CanonIdentityError("Event description is required for identity derivation.")
    if not is_valid_canon_event_type(event_type):
        raise CanonIdentityError(
            f"Unknown canon event type {event_type!r}. "
            "Register it with register_canon_event_type first."
        )
    return _event_id(event_type, description, ts), _canonical_event_id(event_type, description, ts)


def create_event(
    event_type: str,
    description: str,
    *,
    temporal_ref: TemporalReference | None = None,
    time_span: TimeSpan | None = None,
    confidence: CanonEventConfidence | None = None,
    evidence_refs: tuple[EventReference, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: CanonProvenance | None = None,
) -> CanonEvent:
    """Create a deterministic :class:`CanonEvent`.

    ``event_id`` is derived from event_type + description + normalized temporal
    ref (never a UUID, timestamp-of-creation, or storage id).

    ``event_type`` may be a built-in :class:`CanonicalEventType` or a registered
    extension string (see :func:`register_canon_event_type`).
    """
    if not normalize_description(description):
        raise CanonValidationError("Event description is required.")

    if not is_valid_canon_event_type(event_type):
        raise CanonValidationError(
            f"Unknown canon event type {event_type!r}. "
            "Register it with register_canon_event_type first."
        )

    eid = _event_id(event_type, description, temporal_ref)

    event = CanonEvent(
        event_id=eid,
        event_type=event_type,
        description=str(description).strip(),
        temporal_ref=temporal_ref,
        time_span=time_span,
        confidence=confidence,
        evidence_refs=tuple(evidence_refs) if evidence_refs is not None else (),
        metadata=deepcopy(metadata or {}),
        provenance=provenance,
    )

    result = validate_canon_event(event)
    if not result.valid:
        raise CanonValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return event


def _rebuild_event(
    event: CanonEvent,
    **overrides: Any,
) -> CanonEvent:
    """Return a new CanonEvent with selected fields overridden (immutable rebuild)."""
    return CanonEvent(
        event_id=overrides.get("event_id", event.event_id),
        event_type=overrides.get("event_type", event.event_type),
        description=overrides.get("description", event.description),
        temporal_ref=overrides.get("temporal_ref", event.temporal_ref),
        time_span=overrides.get("time_span", event.time_span),
        confidence=overrides.get("confidence", event.confidence),
        status=overrides.get("status", event.status),
        evidence_refs=overrides.get("evidence_refs", event.evidence_refs),
        metadata=deepcopy(overrides.get("metadata", event.metadata)),
        provenance=overrides.get("provenance", event.provenance),
    )


def canonicalize_canon_event(
    event: CanonEvent,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: CanonProvenance | None = None,
    confidence: CanonEventConfidence | None = None,
    temporal_ref: TemporalReference | None = None,
    time_span: TimeSpan | None = None,
) -> CanonicalCanonEvent:
    """Canonicalize a :class:`CanonEvent` into a :class:`CanonicalCanonEvent`.

    The ``canonical_id`` is derived from the deterministic identity so the same
    event canonicalizes to one id regardless of source.
    """
    if event is None:
        raise CanonValidationError("Cannot canonicalize a None canon event.")

    validation_result = validate_canon_event(event)
    if not validation_result.valid:
        raise CanonValidationError(
            "Cannot canonicalize an invalid event: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    canon_ts = temporal_ref if temporal_ref is not None else event.temporal_ref
    canon_span = time_span if time_span is not None else event.time_span
    canon_conf = confidence if confidence is not None else event.confidence
    canon_prov = provenance if provenance is not None else event.provenance

    cid = _canonical_event_id(event.event_type, event.description, canon_ts)

    if is_duplicate_of == cid:
        raise CanonValidationError(
            "Canonical event must not be an exact duplicate of itself."
        )

    if is_duplicate_of is not None and not is_duplicate_of.startswith("canon_"):
        raise CanonValidationError("is_duplicate_of must be a 'canon_' id.")

    merged_metadata = deepcopy(dict(metadata) if metadata is not None else dict(event.metadata))

    canonical = CanonicalCanonEvent(
        canonical_id=cid,
        event_id=event.event_id,
        event_type=event.event_type,
        description=event.description,
        temporal_ref=canon_ts,
        time_span=canon_span,
        confidence=canon_conf,
        status=event.status,
        evidence_refs=event.evidence_refs,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=merged_metadata,
        provenance=canon_prov,
    )

    result = validate_canonical_canon_event(canonical)
    if not result.valid:
        raise CanonValidationError("; ".join(i.message for i in result.issues))
    return canonical


def merge_events(
    primary: CanonEvent,
    secondary: CanonEvent,
    *,
    into: CanonEvent | None = None,
) -> CanonEvent:
    """Merge two canon events into one, preserving all evidence and metadata.

    The merge target is ``into`` if provided, otherwise ``primary``. The losing
    event's evidence references are folded into the winner. Types and
    descriptions must match; conflicts raise :class:`CanonMergeError`.

    Merge lineage is recorded in the resulting provenance.
    """
    if primary is None or secondary is None:
        raise CanonMergeError("Cannot merge a None canon event.")

    target = into if into is not None else primary

    if target.event_type != secondary.event_type:
        raise CanonMergeError(
            f"Cannot merge events of different types: "
            f"{target.event_type} vs {secondary.event_type}."
        )

    if normalize_description(target.description) != normalize_description(secondary.description):
        raise CanonMergeError(
            f"Cannot merge events with different descriptions: "
            f"{target.description!r} vs {secondary.description!r}."
        )

    # Deduplicate evidence refs by reference_id (EventReference is not hashable).
    seen_ids: set[str] = set()
    merged_refs: list[EventReference] = []
    for ref in (*target.evidence_refs, *secondary.evidence_refs):
        if ref.reference_id not in seen_ids:
            seen_ids.add(ref.reference_id)
            merged_refs.append(ref)

    existing_lineage: tuple[str, ...] = ()
    if target.provenance is not None:
        existing_lineage = target.provenance.merge_lineage
    secondary_lineage: tuple[str, ...] = (
        *(() if secondary.provenance is None else secondary.provenance.merge_lineage),
        secondary.event_id,
    )

    all_lineage = (*existing_lineage, *secondary_lineage)
    merged_provenance: CanonProvenance | None = None
    if target.provenance is not None or secondary.provenance is not None:
        base_prov = target.provenance or secondary.provenance
        if base_prov is None:
            raise CanonError("Provenance merge: at least one source must have a provenance.")
        merged_provenance = CanonProvenance(
            origin=base_prov.origin,
            acquisition_method=base_prov.acquisition_method,
            chain_of_custody=base_prov.chain_of_custody,
            evidence_references=base_prov.evidence_references,
            claim_references=base_prov.claim_references,
            entity_references=base_prov.entity_references,
            relationship_references=base_prov.relationship_references,
            merge_lineage=all_lineage,
            confidence=base_prov.confidence,
            metadata=deepcopy(base_prov.metadata),
        )
    elif all_lineage:
        merged_provenance = CanonProvenance(
            origin=str(target.description).strip(),
            acquisition_method="merge",
            chain_of_custody=(),
            merge_lineage=all_lineage,
        )

    merged = CanonEvent(
        event_id=target.event_id,
        event_type=target.event_type,
        description=target.description,
        temporal_ref=target.temporal_ref,
        time_span=target.time_span,
        confidence=_merge_confidence(target, secondary),
        evidence_refs=tuple(merged_refs),
        metadata={**secondary.metadata, **target.metadata},
        provenance=merged_provenance,
    )

    result = validate_canon_event(merged)
    if not result.valid:
        raise CanonValidationError("; ".join(i.message for i in result.issues))
    return merged


def _merge_confidence(
    primary: CanonEvent, secondary: CanonEvent
) -> CanonEventConfidence | None:
    """Combine confidence from two events during a merge.

    The more confident of the two surviving confidences wins. If neither has
    confidence, returns ``None``.
    """
    if primary.confidence is None and secondary.confidence is None:
        return None
    if primary.confidence is None:
        return secondary.confidence
    if secondary.confidence is None:
        return primary.confidence
    return (
        primary.confidence
        if primary.confidence.overall >= secondary.confidence.overall
        else secondary.confidence
    )


def split_event(
    event: CanonEvent,
    split_into: tuple[CanonEvent, ...],
) -> CanonEvent:
    """Split an event into one of its sub-events (canonical split).

    The first element of ``split_into`` becomes the surviving event. This is a
    semantic operation: the surviving event retains its identity, and the split
    is recorded in the merge lineage so every canon event remains explainable.

    Raises :class:`CanonSplitError` if ``split_into`` is empty, or
    :class:`CanonValidationError` if any split target is invalid.
    """
    if event is None:
        raise CanonSplitError("Cannot split a None canon event.")
    if not split_into:
        raise CanonSplitError("split_event requires at least one target event.")

    surviving = split_into[0]

    for target in split_into:
        result = validate_canon_event(target)
        if not result.valid:
            raise CanonValidationError(
                "; ".join(i.message for i in result.issues)
            )

    if surviving.provenance is None:
        surviving_provenance = CanonProvenance(
            origin=str(event.description).strip() if event.description else "unknown",
            acquisition_method="split",
            chain_of_custody=(),
            merge_lineage=(event.event_id,),
        )
    else:
        surviving_provenance = CanonProvenance(
            origin=surviving.provenance.origin,
            acquisition_method=surviving.provenance.acquisition_method,
            chain_of_custody=surviving.provenance.chain_of_custody,
            evidence_references=surviving.provenance.evidence_references,
            claim_references=surviving.provenance.claim_references,
            entity_references=surviving.provenance.entity_references,
            relationship_references=surviving.provenance.relationship_references,
            merge_lineage=(*surviving.provenance.merge_lineage, event.event_id),
            confidence=surviving.provenance.confidence,
            metadata=deepcopy(surviving.provenance.metadata),
        )

    return _rebuild_event(
        surviving,
        provenance=surviving_provenance,
    )


def update_confidence(
    event: CanonEvent,
    level: float,
    *,
    method: str = "explicit",
    evidence_ids: tuple[str, ...] | None = None,
    claim_ids: tuple[str, ...] | None = None,
    sources: tuple[str, ...] | None = None,
    metadata: dict[str, Any] | None = None,
) -> CanonEvent:
    """Return a new :class:`CanonEvent` with updated confidence (immutable).

    Replaces the event's ``confidence`` with a new
    :class:`CanonEventConfidence`. When ``evidence_ids``, ``claim_ids``,
    or ``sources`` are ``None``, they inherit from the existing confidence
    (or defaults). ``metadata`` replaces the existing metadata entirely when
    provided.

    ``level`` sets the occurrence confidence; temporal and ordering confidence
    inherit from the existing confidence (or default to 1.0).

    Raises :class:`ValueError` if ``level`` is outside [0, 1].
    """
    if level < 0.0 or level > 1.0:
        raise ValueError(
            f"Confidence level must be in [0, 1], got {level}."
        )

    existing = event.confidence
    base = existing if existing is not None else CanonEventConfidence()

    new_confidence = CanonEventConfidence(
        occurrence=level,
        temporal=base.temporal,
        ordering=base.ordering,
        method=method,
        evidence_ids=tuple(evidence_ids) if evidence_ids is not None else base.evidence_ids,
        claim_ids=tuple(claim_ids) if claim_ids is not None else base.claim_ids,
        sources=tuple(sources) if sources is not None else base.sources,
        metadata=deepcopy(dict(metadata) if metadata is not None else dict(base.metadata)),
    )

    new_event = _rebuild_event(event, confidence=new_confidence)

    result = validate_canon_event(new_event)
    if not result.valid:
        raise CanonValidationError("; ".join(i.message for i in result.issues))
    return new_event


def attach_provenance(
    event: CanonEvent,
    provenance: CanonProvenance,
) -> CanonEvent:
    """Return a new :class:`CanonEvent` with provenance attached (immutable).

    If the event already has provenance, the new provenance replaces it.
    Raises :class:`CanonValidationError` for invalid provenance.
    """
    result = validate_canon_provenance(provenance)
    if not result.valid:
        raise CanonValidationError(
            "; ".join(i.message for i in result.issues)
        )

    return _rebuild_event(event, provenance=provenance)


def sort_canon(
    events: list[CanonEvent | CanonicalCanonEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
) -> list[CanonEvent | CanonicalCanonEvent]:
    """Return a new list of events in deterministic order (immutable sort).

    Delegates to :mod:`erie.canon.ordering`.
    """
    return _sort_canon(events, direction=direction)


def order_events(
    events: list[CanonEvent | CanonicalCanonEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
    detect_conflicts: bool = True,
) -> OrderingResult:
    """Order canon events deterministically (immutable, returns new result).

    Delegates to :mod:`erie.canon.ordering`. See the ordering module
    docstring for the full strategy.
    """
    return _order_events(
        events, direction=direction, detect_conflicts=detect_conflicts
    )


def validate(
    event: CanonEvent | CanonicalCanonEvent | None,
) -> Any:
    """Validate a canon event or canonical canon event (convenience wrapper).

    Returns :class:`ValidationResult`. For :class:`CanonEvent`, validates via
    :func:`validate_canon_event`; for :class:`CanonicalCanonEvent`, via
    :func:`validate_canonical_canon_event`. ``None`` is always invalid.
    """
    if event is None:
        from erie.canon.validation import ValidationIssue, ValidationResult

        return ValidationResult.fail(
            ValidationIssue(code="missing_event", message="CanonEvent must not be null.")
        )
    if isinstance(event, CanonicalCanonEvent):
        return validate_canonical_canon_event(event)
    return validate_canon_event(event)
