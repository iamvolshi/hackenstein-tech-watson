"""Entity resolution classification.

Pure classification of how a candidate entity relates to existing canonical
entities. Preserves the resolution vocabulary from the ERIE knowledge layer
(``erie.knowledge.models.ResolutionKind``) but scoped to entity identity:
duplicate detection, alias matching, and contradiction on type mismatch.
"""

from __future__ import annotations

from dataclasses import dataclass

from erie.entities.identity import normalize_name
from erie.entities.models import (
    CanonicalEntity,
    Entity,
    ResolutionKind,
)

__all__ = [
    "EntityResolution",
    "classify_resolution",
]


@dataclass(frozen=True)
class EntityResolution:
    """The classification of a single candidate entity against canonicals."""

    candidate_id: str
    kind: ResolutionKind
    canonical_id: str | None = None
    matched_alias: str | None = None


def classify_resolution(
    candidate: Entity | None,
    existing: CanonicalEntity | None,
) -> EntityResolution:
    """Classify a candidate entity against an existing canonical entity.

    Resolution rules (deterministic, pure):
      1. No existing canonical -> ``INDEPENDENT`` (new entity).
      2. ``candidate.entity_id`` matches ``existing.entity_id`` -> ``DUPLICATE``
         (same canonical name + type).
      3. The candidate's canonical name normalizes to the existing canonical
         name (identical normalized name + identical type) -> ``DUPLICATE``.
      4. Any alias of the candidate normalizes to the existing canonical name
         or any alias of the existing entity -> ``DUPLICATE`` (cross-alias).
      5. The names match but the types differ -> ``CONTRADICTORY`` (same name,
         different kind of entity).
      6. Otherwise -> ``INDEPENDENT``.

    ``REFINED`` and ``SUPERSEDED`` require external lineage metadata (revision
    groups) and are not classified by name alone; callers with revision group
    information should classify those explicitly.
    """
    if existing is None:
        if candidate is None:
            return EntityResolution(
                candidate_id="",
                kind=ResolutionKind.INDEPENDENT,
            )
        return EntityResolution(
            candidate_id=candidate.entity_id,
            kind=ResolutionKind.INDEPENDENT,
        )

    if candidate is None:
        return EntityResolution(
            candidate_id="",
            kind=ResolutionKind.INDEPENDENT,
            canonical_id=existing.canonical_id,
        )

    # Direct entity_id match.
    if candidate.entity_id == existing.entity_id:
        return EntityResolution(
            candidate_id=candidate.entity_id,
            kind=ResolutionKind.DUPLICATE,
            canonical_id=existing.canonical_id,
        )

    candidate_norm = normalize_name(candidate.canonical_name)
    existing_norm = normalize_name(existing.canonical_name)

    # Name match with different type -> contradictory.
    if candidate_norm == existing_norm and candidate.type != existing.type:
        return EntityResolution(
            candidate_id=candidate.entity_id,
            kind=ResolutionKind.CONTRADICTORY,
            canonical_id=existing.canonical_id,
        )

    # Name match (same type) -> duplicate.
    if candidate_norm == existing_norm and candidate.type == existing.type:
        return EntityResolution(
            candidate_id=candidate.entity_id,
            kind=ResolutionKind.DUPLICATE,
            canonical_id=existing.canonical_id,
        )

    # Alias matches are DUPLICATE when the types agree, CONTRADICTORY when they
    # differ — mirroring the canonical-name rule above (a shared normalized
    # string across different entity kinds is a conflict, not a merge).
    same_type = candidate.type == existing.type
    alias_kind = ResolutionKind.DUPLICATE if same_type else ResolutionKind.CONTRADICTORY

    # Cross-alias match: any candidate alias matches existing canonical name.
    for alias in candidate.aliases:
        if alias.normalized == existing_norm:
            return EntityResolution(
                candidate_id=candidate.entity_id,
                kind=alias_kind,
                canonical_id=existing.canonical_id,
                matched_alias=alias.alias if same_type else None,
            )

    # Cross-alias match: any existing alias matches candidate canonical name.
    for alias in existing.aliases:
        if alias.normalized == candidate_norm:
            return EntityResolution(
                candidate_id=candidate.entity_id,
                kind=alias_kind,
                canonical_id=existing.canonical_id,
                matched_alias=alias.alias if same_type else None,
            )

    # Cross-alias match: any candidate alias matches any existing alias.
    existing_alias_norms = {a.normalized for a in existing.aliases}
    for alias in candidate.aliases:
        if alias.normalized in existing_alias_norms:
            return EntityResolution(
                candidate_id=candidate.entity_id,
                kind=alias_kind,
                canonical_id=existing.canonical_id,
                matched_alias=alias.alias if same_type else None,
            )

    return EntityResolution(
        candidate_id=candidate.entity_id,
        kind=ResolutionKind.INDEPENDENT,
    )
