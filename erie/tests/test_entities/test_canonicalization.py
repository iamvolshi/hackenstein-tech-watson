"""Tests for the canonicalization module and split_entity lifecycle.

Covers:
  - canonicalize_entity (deterministic canonical_id, deduplication, lineage)
  - canonicalize_with_provenance (combined canonicalize + provenance attach)
  - attach_aliases (immutable alias attachment)
  - attach_provenance (immutable provenance replacement)
  - split_entity (canonical split semantics)
  - merge_lineage tracking through canonicalization and merge
"""

from __future__ import annotations

from typing import Any

import pytest

from erie.entities.aliases import make_alias
from erie.entities.canonicalization import (
    attach_aliases,
    attach_provenance,
    canonicalize_entity,
    canonicalize_with_provenance,
)
from erie.entities.exceptions import (
    CanonicalizationError,
    EntityValidationError,
)
from erie.entities.identity import canonical_entity_id
from erie.entities.lifecycle import (
    create_entity,
    merge_entities,
    split_entity,
)
from erie.entities.models import (
    AliasKind,
    Entity,
    EntityConfidence,
    EntityProvenance,
    EntityStatus,
    EntityType,
)
from erie.entities.validation import (
    validate_canonical_entity,
    validate_entity,
)


def _entity(
    name: str = "Alice",
    entity_type: EntityType = EntityType.PERSON,
    *,
    confidence: EntityConfidence | None = None,
    raw_aliases: tuple[str, ...] = (),
    status: EntityStatus = EntityStatus.ACTIVE,
    metadata: dict[str, Any] | None = None,
    provenance: EntityProvenance | None = None,
) -> Entity:
    return create_entity(
        name,
        entity_type,
        canonical_name=None,
        raw_aliases=raw_aliases,
        status=status,
        confidence=confidence,
        metadata=metadata,
        provenance=provenance,
    )


class TestCanonicalizeEntity:
    def test_canonical_id_derived_from_name(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        assert can.canonical_id == canonical_entity_id("Alice", EntityType.PERSON)
        assert can.canonical_id.startswith("canonical_")

    def test_same_content_dedup(self) -> None:
        a = canonicalize_entity(create_entity("Alice", EntityType.PERSON))
        b = canonicalize_entity(create_entity("Alice", EntityType.PERSON))
        assert a.canonical_id == b.canonical_id

    def test_different_name_different_canonical(self) -> None:
        a = canonicalize_entity(create_entity("Alice", EntityType.PERSON))
        b = canonicalize_entity(create_entity("Bob", EntityType.PERSON))
        assert a.canonical_id != b.canonical_id

    def test_case_insensitive_dedup(self) -> None:
        a = canonicalize_entity(create_entity("Alice", EntityType.PERSON))
        b = canonicalize_entity(create_entity("ALICE", EntityType.PERSON))
        assert a.canonical_id == b.canonical_id

    def test_preserves_entity_id(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        assert can.entity_id == entity.entity_id

    def test_preserves_aliases(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON, raw_aliases=("Al",)
        )
        can = canonicalize_entity(entity)
        assert len(can.aliases) == 1
        assert can.aliases[0].normalized == "al"

    def test_invalid_entity_raises(self) -> None:
        bad = Entity(
            entity_id="broken", type=EntityType.PERSON, canonical_name="Alice",
        )
        with pytest.raises(CanonicalizationError):
            canonicalize_entity(bad)

    def test_none_entity_raises(self) -> None:
        with pytest.raises(CanonicalizationError):
            canonicalize_entity(None)  # type: ignore[arg-type]

    def test_exact_duplicate_of_recorded(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity, is_duplicate_of="canonical_other")
        assert can.exact_duplicate_of == "canonical_other"

    def test_self_duplicate_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        with pytest.raises(CanonicalizationError):
            canonicalize_entity(entity, is_duplicate_of=can.canonical_id)

    def test_invalid_duplicate_of_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(CanonicalizationError):
            canonicalize_entity(entity, is_duplicate_of="not_canonical")

    def test_revision_group_recorded(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity, revision_group_id="group_1")
        assert can.revision_group_id == "group_1"

    def test_validated_after_canonicalization(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        assert validate_canonical_entity(can).valid is True

    def test_preserves_confidence(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.8, method="formula"),
        )
        can = canonicalize_entity(entity)
        assert can.confidence is not None
        assert can.confidence.level == 0.8

    def test_preserves_status(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON, status=EntityStatus.RETIRED,
        )
        can = canonicalize_entity(entity)
        assert can.status == EntityStatus.RETIRED

    def test_idempotent_canonicalization(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        first = canonicalize_entity(entity)
        second = canonicalize_entity(entity)
        assert first == second


class TestCanonicalizeWithProvenance:
    def test_attaches_provenance(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(
            origin="test_src", acquisition_method="extraction",
        )
        can = canonicalize_with_provenance(entity, prov)
        assert can.provenance is not None
        assert can.provenance.origin == "test_src"

    def test_invalid_provenance_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(origin="", acquisition_method="extraction")
        with pytest.raises(EntityValidationError):
            canonicalize_with_provenance(entity, prov)

    def test_preserves_canonical_id(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
        )
        can = canonicalize_with_provenance(entity, prov)
        assert can.canonical_id == canonical_entity_id("Alice", EntityType.PERSON)


class TestAttachAliases:
    def test_adds_aliases(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        alias = make_alias("Al", AliasKind.ALIAS)
        result = attach_aliases(entity, (alias,))
        assert len(result.aliases) == 1
        assert result.aliases[0].normalized == "al"

    def test_preserves_existing_aliases(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        alias = make_alias("Al", AliasKind.ALIAS)
        result = attach_aliases(entity, (alias,))
        assert len(result.aliases) == 2

    def test_deduplicates(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        alias1 = make_alias("John Smith")
        alias2 = make_alias("JOHN SMITH")
        result = attach_aliases(entity, (alias1, alias2))
        assert len(result.aliases) == 1

    def test_conflict_with_canonical_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        alias = make_alias("Alice")
        with pytest.raises(Exception):
            attach_aliases(entity, (alias,))

    def test_immutable(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        alias = make_alias("Al")
        attach_aliases(entity, (alias,))
        assert len(entity.aliases) == 0

    def test_none_entity_rejected(self) -> None:
        alias = make_alias("Al")
        with pytest.raises(EntityValidationError):
            attach_aliases(None, (alias,))  # type: ignore[arg-type]


class TestAttachProvenance:
    def test_attaches_provenance(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
        )
        result = attach_provenance(entity, prov)
        assert result.provenance is not None
        assert result.provenance.origin == "src"

    def test_replaces_existing_provenance(self) -> None:
        old_prov = EntityProvenance(
            origin="old", acquisition_method="manual",
        )
        entity = create_entity(
            "Alice", EntityType.PERSON, provenance=old_prov,
        )
        new_prov = EntityProvenance(
            origin="new", acquisition_method="auto",
        )
        result = attach_provenance(entity, new_prov)
        assert result.provenance is not None
        assert result.provenance.origin == "new"

    def test_invalid_provenance_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(origin="", acquisition_method="extraction")
        with pytest.raises(EntityValidationError):
            attach_provenance(entity, prov)

    def test_immutable(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
        )
        attach_provenance(entity, prov)
        assert entity.provenance is None


class TestSplitEntity:
    def test_returns_surviving_entity(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        survivor = create_entity("Alice", EntityType.PERSON)
        result = split_entity(entity, (survivor,))
        assert result.entity_id == survivor.entity_id

    def test_records_split_in_merge_lineage(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        survivor = create_entity("Alice", EntityType.PERSON)
        result = split_entity(entity, (survivor,))
        assert result.provenance is not None
        assert entity.entity_id in result.provenance.merge_lineage

    def test_empty_split_targets_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(Exception):
            split_entity(entity, ())

    def test_none_entity_rejected(self) -> None:
        with pytest.raises(Exception):
            split_entity(None, ())  # type: ignore[arg-type]

    def test_preserves_survivor_identity(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
        survivor = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        result = split_entity(entity, (survivor,))
        assert result.entity_id == survivor.entity_id
        assert len(result.aliases) == 1
        assert result.aliases[0].normalized == "aj"

    def test_merges_lineage_into_existing_provenance(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        survivor = create_entity(
            "Alice", EntityType.PERSON,
            provenance=EntityProvenance(
                origin="src", acquisition_method="extraction",
            ),
        )
        result = split_entity(entity, (survivor,))
        assert result.provenance is not None
        assert result.provenance.origin == "src"
        assert entity.entity_id in result.provenance.merge_lineage

    def test_validates_after_split(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        survivor = create_entity("Alice", EntityType.PERSON)
        result = split_entity(entity, (survivor,))
        assert validate_entity(result).valid is True


class TestMergeLineage:
    def test_merge_records_lineage(self) -> None:
        a = create_entity("Alice", EntityType.PERSON)
        b = create_entity("Alice", EntityType.PERSON)
        merged = merge_entities(a, b)
        assert merged.provenance is not None
        assert b.entity_id in merged.provenance.merge_lineage

    def test_merge_preserves_confidence(self) -> None:
        a = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.8),
        )
        b = create_entity("Alice", EntityType.PERSON)
        merged = merge_entities(a, b)
        assert merged.confidence is not None
        assert merged.confidence.level == 0.8

    def test_merge_takes_more_confident(self) -> None:
        a = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.3),
        )
        b = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.9),
        )
        merged = merge_entities(a, b)
        assert merged.confidence is not None
        assert merged.confidence.level == 0.9

    def test_merge_no_confidence_stays_none(self) -> None:
        a = create_entity("Alice", EntityType.PERSON)
        b = create_entity("Alice", EntityType.PERSON)
        merged = merge_entities(a, b)
        assert merged.confidence is None

    def test_merge_preserves_supporting_references(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            supporting_references=("ref1", "ref2"),
        )
        a = create_entity("Alice", EntityType.PERSON, provenance=prov)
        b = create_entity("Alice", EntityType.PERSON)
        merged = merge_entities(a, b)
        assert merged.provenance is not None
        assert merged.provenance.supporting_references == ("ref1", "ref2")

    def test_merge_preserves_supporting_relationships(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            supporting_relationships=("rel1", "rel2"),
        )
        a = create_entity("Alice", EntityType.PERSON, provenance=prov)
        b = create_entity("Alice", EntityType.PERSON)
        merged = merge_entities(a, b)
        assert merged.provenance is not None
        assert merged.provenance.supporting_relationships == ("rel1", "rel2")


class TestUpdateConfidenceOnCanonical:
    def test_confidence_survives_canonicalization(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.8, method="formula"),
        )
        can = canonicalize_entity(entity)
        assert can.confidence is not None
        assert can.confidence.level == 0.8
        assert can.confidence.method == "formula"


class TestNestedMetadataIsolation:
    def test_canonicalization_detaches_nested_metadata(self) -> None:
        entity = _entity(metadata={"nested": {"tags": ["source"]}})

        canonical = canonicalize_entity(entity)
        canonical.metadata["nested"]["tags"].append("canonical")

        assert entity.metadata["nested"]["tags"] == ["source"]
