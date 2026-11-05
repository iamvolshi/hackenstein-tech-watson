"""Tests for entity models (frozen immutability, fields, str)."""

from __future__ import annotations

import pytest

from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    ChainEntry,
    Entity,
    EntityAlias,
    EntityConfidence,
    EntityIdentity,
    EntityProvenance,
    EntityStatus,
    EntityType,
    ResolutionKind,
)


class TestEntityAlias:
    def test_str_returns_alias(self) -> None:
        alias = EntityAlias(alias="Johnny", kind=AliasKind.NICKNAME, normalized="johnny")
        assert str(alias) == "Johnny"

    def test_immutable(self) -> None:
        alias = EntityAlias(alias="Johnny", kind=AliasKind.NICKNAME, normalized="johnny")
        with pytest.raises(Exception):
            alias.alias = "changed"  # type: ignore[misc]

    def test_defaults(self) -> None:
        alias = EntityAlias(alias="test")
        assert alias.kind == AliasKind.ALIAS
        assert alias.normalized == "test"


class TestEntity:
    def test_str_returns_entity_id(self) -> None:
        entity = Entity(entity_id="entity_abc123", type=EntityType.PERSON, canonical_name="Alice")
        assert str(entity) == "entity_abc123"

    def test_immutable(self) -> None:
        entity = Entity(entity_id="entity_x", type=EntityType.PERSON, canonical_name="Alice")
        with pytest.raises(Exception):
            entity.canonical_name = "Bob"  # type: ignore[misc]

    def test_defaults(self) -> None:
        entity = Entity(entity_id="entity_x", type=EntityType.PERSON, canonical_name="Alice")
        assert entity.aliases == ()
        assert entity.status == EntityStatus.ACTIVE
        assert entity.confidence is None
        assert entity.metadata == {}
        assert entity.provenance is None

    def test_str_type(self) -> None:
        entity = Entity(entity_id="entity_x", type="custom_type", canonical_name="Alice")
        assert entity.type == "custom_type"


class TestEntityConfidence:
    def test_defaults(self) -> None:
        conf = EntityConfidence()
        assert conf.level == 1.0
        assert conf.method == "explicit"
        assert conf.evidence_ids == ()
        assert conf.claim_ids == ()
        assert conf.weight == 1.0
        assert conf.sources == ()
        assert conf.metadata == {}

    def test_immutable(self) -> None:
        conf = EntityConfidence(level=0.8)
        with pytest.raises(Exception):
            conf.level = 0.9  # type: ignore[misc]

    def test_level_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            EntityConfidence(level=1.5)

    def test_level_negative_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            EntityConfidence(level=-0.1)

    def test_weight_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            EntityConfidence(level=0.5, weight=1.5)

    def test_weight_negative_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            EntityConfidence(level=0.5, weight=-0.1)

    def test_level_one_valid(self) -> None:
        conf = EntityConfidence(level=1.0)
        assert conf.level == 1.0

    def test_level_zero_valid(self) -> None:
        conf = EntityConfidence(level=0.0)
        assert conf.level == 0.0

    def test_custom_method(self) -> None:
        conf = EntityConfidence(level=0.8, method="formula")
        assert conf.method == "formula"

    def test_custom_evidence_ids(self) -> None:
        conf = EntityConfidence(level=0.8, evidence_ids=("e1", "e2"))
        assert conf.evidence_ids == ("e1", "e2")

    def test_custom_claim_ids(self) -> None:
        conf = EntityConfidence(level=0.8, claim_ids=("c1",))
        assert conf.claim_ids == ("c1",)

    def test_custom_sources(self) -> None:
        conf = EntityConfidence(level=0.8, sources=("src1",))
        assert conf.sources == ("src1",)

    def test_custom_metadata(self) -> None:
        conf = EntityConfidence(level=0.8, metadata={"k": "v"})
        assert conf.metadata == {"k": "v"}


class TestCanonicalEntity:
    def test_str_returns_canonical_id(self) -> None:
        can = CanonicalEntity(
            canonical_id="canonical_abc", entity_id="entity_x",
            type=EntityType.PERSON, canonical_name="Alice",
        )
        assert str(can) == "canonical_abc"

    def test_defaults(self) -> None:
        can = CanonicalEntity(
            canonical_id="canonical_x", entity_id="entity_y",
            type=EntityType.PERSON, canonical_name="Alice",
        )
        assert can.aliases == ()
        assert can.status == EntityStatus.ACTIVE
        assert can.exact_duplicate_of is None
        assert can.revision_group_id is None
        assert can.metadata == {}
        assert can.provenance is None


class TestEntityIdentity:
    def test_fields(self) -> None:
        ident = EntityIdentity(
            entity_id="entity_x",
            canonical_id="canonical_y",
            type=EntityType.PERSON,
            normalized_name="alice",
            alias_count=2,
        )
        assert ident.entity_id == "entity_x"
        assert ident.canonical_id == "canonical_y"
        assert ident.type == EntityType.PERSON
        assert ident.normalized_name == "alice"
        assert ident.alias_count == 2

    def test_immutable(self) -> None:
        ident = EntityIdentity(
            entity_id="e1", canonical_id="c1",
            type=EntityType.PERSON, normalized_name="a",
        )
        with pytest.raises(Exception):
            ident.entity_id = "e2"  # type: ignore[misc]


class TestChainEntry:
    def test_defaults(self) -> None:
        entry = ChainEntry(stage="created", actor="system")
        assert entry.description == ""
        assert entry.occurred_at is None
        assert entry.metadata == {}


class TestEntityProvenance:
    def test_defaults(self) -> None:
        prov = EntityProvenance(origin="test", acquisition_method="extraction")
        assert prov.chain_of_custody == ()
        assert prov.supporting_references == ()
        assert prov.supporting_relationships == ()
        assert prov.merge_lineage == ()
        assert prov.confidence == 1.0
        assert prov.confidence_method == "explicit"
        assert prov.metadata == {}

    def test_custom_supporting_references(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="extraction",
            supporting_references=("ref1", "ref2"),
        )
        assert prov.supporting_references == ("ref1", "ref2")

    def test_custom_supporting_relationships(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="extraction",
            supporting_relationships=("rel1",),
        )
        assert prov.supporting_relationships == ("rel1",)

    def test_custom_merge_lineage(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="extraction",
            merge_lineage=("entity_1", "entity_2"),
        )
        assert prov.merge_lineage == ("entity_1", "entity_2")

    def test_custom_confidence(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="extraction",
            confidence=0.75, confidence_method="formula",
        )
        assert prov.confidence == 0.75
        assert prov.confidence_method == "formula"

    def test_immutable(self) -> None:
        prov = EntityProvenance(origin="test", acquisition_method="extraction")
        with pytest.raises(Exception):
            prov.origin = "changed"  # type: ignore[misc]


class TestEntityStatus:
    def test_values(self) -> None:
        assert EntityStatus.ACTIVE.value == "active"
        assert EntityStatus.MERGED.value == "merged"
        assert EntityStatus.RETIRED.value == "retired"


class TestResolutionKind:
    def test_values(self) -> None:
        assert ResolutionKind.DUPLICATE.value == "duplicate"
        assert ResolutionKind.REFINED.value == "refined"
        assert ResolutionKind.SUPERSEDED.value == "superseded"
        assert ResolutionKind.CONTRADICTORY.value == "contradictory"
        assert ResolutionKind.INDEPENDENT.value == "independent"


class TestEntityType:
    def test_values(self) -> None:
        assert EntityType.PERSON.value == "person"
        assert EntityType.SPECIALIST.value == "specialist"
