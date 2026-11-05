"""Chronos noun registry.

The noun registry is the first searchable knowledge surface of Chronos. It
answers deterministically:

  "Does this organization know about X?"

The registry is derived from a world's canonical knowledge objects — every
discovered noun is a KnowledgeObject, and each registry entry mirrors its
object: canonical identity, canonical name, display name, ontology concept,
occurrence count, knowledge maturity, checksum, and synchronization state.

Lookup is deterministic and requires no evidence retrieval: by canonical
identity or by canonical name. Absence is a deterministic result, not an
error. Nothing deeper is processed here — no verbs, relationships, events,
timelines, or reasoning.
"""

from __future__ import annotations

from erie.chronos.exceptions import ChronosCompositionError, ChronosValidationError
from erie.chronos.identity import canonical_registry_id
from erie.chronos.models import (
    ChronosWorld,
    KnowledgeObject,
    NounRecord,
    NounRegistry,
    NounRegistrySummary,
)
from erie.chronos.ontology import primitive_category_for
from erie.chronos.validation import (
    compute_noun_registry_summary,
    validate_noun_registry,
)

__all__ = [
    "derive_noun_registry",
    "lookup_noun",
    "nouns",
]


def _record_for(obj: KnowledgeObject) -> NounRecord:
    return NounRecord(
        noun_id=obj.object_id,
        canonical_name=obj.object_key,
        display_name=obj.display_name or obj.object_key,
        concept_id=obj.concept,
        primitive_category=primitive_category_for(obj.concept),
        occurrence_count=obj.occurrence_count,
        evidence_count=obj.evidence_count,
        maturity=obj.maturity,
        evolution_state=obj.evolution_state,
        advancement_count=obj.advancement_count,
        materialization_state=obj.materialization_state,
        materialization_reason=obj.materialization_reason,
        checksum=obj.checksum,
        sync_state=obj.sync_state,
    )


def derive_noun_registry(world: ChronosWorld) -> NounRegistry:
    """Derive the deterministic noun registry of a world (immutable).

    The registry is derived only — it is never stored independently. Entries
    are ordered deterministically by canonical name.
    """
    if world is None:
        raise ChronosCompositionError("Cannot derive a registry for None.")

    entries = tuple(
        sorted(
            (_record_for(obj) for obj in world.objects),
            key=lambda entry: (entry.canonical_name, entry.noun_id),
        )
    )

    registry = NounRegistry(
        registry_id=canonical_registry_id(world.world_id),
        world_id=world.world_id,
        entries=entries,
        summary=NounRegistrySummary(),
        schema_version=1,
    )
    rebuilt = NounRegistry(
        registry_id=registry.registry_id,
        world_id=registry.world_id,
        entries=registry.entries,
        summary=compute_noun_registry_summary(registry),
        schema_version=registry.schema_version,
    )

    result = validate_noun_registry(rebuilt)
    if not result.valid:
        raise ChronosValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def nouns(registry: NounRegistry) -> tuple[NounRecord, ...]:
    """All noun entries in deterministic order (by canonical name)."""
    return registry.entries


def lookup_noun(registry: NounRegistry, key: str) -> NounRecord | None:
    """Look up a noun by canonical identity or canonical name.

    Returns the matching entry, or None — deterministic absence, never an
    error and never deeper processing.
    """
    if registry is None or not key or not str(key).strip():
        return None
    for entry in registry.entries:
        if entry.noun_id == key or entry.canonical_name == key:
            return entry
    return None
