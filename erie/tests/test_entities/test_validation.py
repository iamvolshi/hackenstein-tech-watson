"""Tests for entity-domain validation (engine invariants only)."""

from __future__ import annotations

from erie.entities.identity import canonical_entity_id, entity_id
from erie.entities.lifecycle import create_entity
from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    ChainEntry,
    Entity,
    EntityAlias,
    EntityConfidence,
    EntityProvenance,
    EntityStatus,
    EntityType,
    register_entity_type,
)
from erie.entities.validation import (
    validate_alias,
    validate_canonical_entity,
    validate_entity,
    validate_entity_provenance,
)


def _entity(
    name: str = "Alice",
    entity_type: EntityType = EntityType.PERSON,
    aliases: tuple[EntityAlias, ...] = (),
    status: EntityStatus = EntityStatus.ACTIVE,
    provenance: EntityProvenance | None = None,
) -> Entity:
    """Helper: create a valid Entity via the lifecycle."""
    return create_entity(
        name,
        entity_type,
        raw_aliases=(),
        status=status,
        provenance=provenance,
    )


def _canonical(
    name: str = "Alice",
    entity_type: EntityType = EntityType.PERSON,
) -> CanonicalEntity:
    """Helper: create a valid CanonicalEntity via canonicalize path."""
    entity = create_entity(name, entity_type)
    cid = canonical_entity_id(name, entity_type)
    return CanonicalEntity(
        canonical_id=cid,
        entity_id=entity.entity_id,
        type=entity_type,
        canonical_name=entity.canonical_name,
        aliases=entity.aliases,
        status=entity.status,
        metadata=dict(entity.metadata),
    )


def _invalid_confidence(level: float = 1.5, weight: float = 1.0) -> EntityConfidence:
    """Create a confidence with out-of-range values (bypass __post_init__)."""
    conf = object.__new__(EntityConfidence)
    conf.__dict__["level"] = level
    conf.__dict__["method"] = "explicit"
    conf.__dict__["evidence_ids"] = ()
    conf.__dict__["claim_ids"] = ()
    conf.__dict__["weight"] = weight
    conf.__dict__["sources"] = ()
    conf.__dict__["metadata"] = {}
    return conf


class TestValidateAlias:
    def test_valid_alias(self) -> None:
        alias = EntityAlias(alias="Johnny", kind=AliasKind.ALIAS, normalized="johnny")
        assert validate_alias(alias).valid is True

    def test_none_is_invalid(self) -> None:
        result = validate_alias(None)
        assert not result.valid
        assert any(i.code == "missing_alias" for i in result.issues)

    def test_empty_alias_text(self) -> None:
        alias = EntityAlias(alias="", normalized="")
        result = validate_alias(alias)
        assert not result.valid
        assert any(i.code == "missing_alias_text" for i in result.issues)

    def test_normalization_mismatch(self) -> None:
        alias = EntityAlias(alias="John Smith", normalized="WRONG", kind=AliasKind.ALIAS)
        result = validate_alias(alias)
        assert not result.valid
        assert any(i.code == "alias_normalization_mismatch" for i in result.issues)


class TestValidateEntity:
    def test_valid_entity(self) -> None:
        result = validate_entity(_entity())
        assert result.valid is True

    def test_none_is_invalid(self) -> None:
        result = validate_entity(None)
        assert not result.valid
        assert any(i.code == "missing_entity" for i in result.issues)

    def test_invalid_entity_id_prefix(self) -> None:
        entity = Entity(entity_id="broken_id", type=EntityType.PERSON, canonical_name="Alice")
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "invalid_entity_id" for i in result.issues)

    def test_missing_canonical_name(self) -> None:
        entity = Entity(entity_id="entity_x", type=EntityType.PERSON, canonical_name="  ")
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "missing_canonical_name" for i in result.issues)

    def test_entity_id_mismatch(self) -> None:
        entity = _entity()
        bad = Entity(
            entity_id="entity_wrong",
            type=entity.type,
            canonical_name=entity.canonical_name,
        )
        result = validate_entity(bad)
        assert not result.valid
        assert any(i.code == "entity_id_mismatch" for i in result.issues)

    def test_invalid_alias_in_entity(self) -> None:
        entity = Entity(
            entity_id=entity_id("Alice", EntityType.PERSON),
            type=EntityType.PERSON,
            canonical_name="Alice",
            aliases=(EntityAlias(alias="Johnny", normalized="WRONG"),),
        )
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "alias_normalization_mismatch" for i in result.issues)

    def test_duplicate_alias_detected(self) -> None:
        entity = Entity(
            entity_id=entity_id("Alice", EntityType.PERSON),
            type=EntityType.PERSON,
            canonical_name="Alice",
            aliases=(
                EntityAlias(alias="Johnny", normalized="johnny"),
                EntityAlias(alias="JOHNNY", normalized="johnny"),
            ),
        )
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "duplicate_alias" for i in result.issues)

    def test_status_mismatch(self) -> None:
        entity = Entity(
            entity_id=entity_id("Alice", EntityType.PERSON),
            type=EntityType.PERSON,
            canonical_name="Alice",
            status="bogus_status",  # type: ignore[arg-type]
        )
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "invalid_status" for i in result.issues)

    def test_invalid_provenance_rejected(self) -> None:
        # An entity carrying provenance that violates invariants (empty origin)
        # must be reported invalid, not silently accepted.
        entity = Entity(
            entity_id=entity_id("Alice", EntityType.PERSON),
            type=EntityType.PERSON,
            canonical_name="Alice",
            provenance=EntityProvenance(origin="", acquisition_method=""),
        )
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)


class TestValidateCanonicalEntity:
    def test_valid_canonical(self) -> None:
        result = validate_canonical_entity(_canonical())
        assert result.valid is True

    def test_none_is_invalid(self) -> None:
        result = validate_canonical_entity(None)
        assert not result.valid

    def test_invalid_canonical_id_prefix(self) -> None:
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id="broken", entity_id=can.entity_id,
            type=can.type, canonical_name=can.canonical_name,
        )
        result = validate_canonical_entity(bad)
        assert not result.valid
        assert any(i.code == "invalid_canonical_id" for i in result.issues)

    def test_canonical_id_mismatch(self) -> None:
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id="canonical_wrong", entity_id=can.entity_id,
            type=can.type, canonical_name=can.canonical_name,
        )
        result = validate_canonical_entity(bad)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)

    def test_invalid_entity_id_prefix(self) -> None:
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id=can.canonical_id, entity_id="broken",
            type=can.type, canonical_name=can.canonical_name,
        )
        result = validate_canonical_entity(bad)
        assert not result.valid
        assert any(i.code == "invalid_entity_id" for i in result.issues)

    def test_self_duplicate_invalid(self) -> None:
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id=can.canonical_id, entity_id=can.entity_id,
            type=can.type, canonical_name=can.canonical_name,
            exact_duplicate_of=can.canonical_id,
        )
        result = validate_canonical_entity(bad)
        assert any(i.code == "self_duplicate" for i in result.issues)

    def test_invalid_duplicate_of(self) -> None:
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id=can.canonical_id, entity_id=can.entity_id,
            type=can.type, canonical_name=can.canonical_name,
            exact_duplicate_of="not_canonical",
        )
        result = validate_canonical_entity(bad)
        assert any(i.code == "invalid_duplicate_of" for i in result.issues)


class TestValidateProvenance:
    def test_none_is_valid(self) -> None:
        assert validate_entity_provenance(None).valid is True

    def test_valid_provenance(self) -> None:
        prov = EntityProvenance(origin="test", acquisition_method="extraction")
        assert validate_entity_provenance(prov).valid is True

    def test_missing_origin(self) -> None:
        prov = EntityProvenance(origin="", acquisition_method="api")
        result = validate_entity_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)

    def test_missing_acquisition_method(self) -> None:
        prov = EntityProvenance(origin="test", acquisition_method="")
        result = validate_entity_provenance(prov)
        assert any(i.code == "missing_acquisition_method" for i in result.issues)

    def test_empty_custody_stage(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="api",
            chain_of_custody=(ChainEntry(stage="", actor="a"),),
        )
        result = validate_entity_provenance(prov)
        assert any(i.code == "empty_custody_stage" for i in result.issues)

    def test_empty_custody_actor(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="api",
            chain_of_custody=(ChainEntry(stage="created", actor=""),),
        )
        result = validate_entity_provenance(prov)
        assert any(i.code == "empty_custody_actor" for i in result.issues)

    def test_valid_custody_entry(self) -> None:
        prov = EntityProvenance(
            origin="test", acquisition_method="api",
            chain_of_custody=(ChainEntry(stage="created", actor="system"),),
        )
        result = validate_entity_provenance(prov)
        assert result.valid is True


class TestEntityIdValidity:
    def test_builtin_type_valid(self) -> None:
        entity = _entity()
        result = validate_entity(entity)
        assert result.valid is True

    def test_registered_type_valid(self) -> None:
        ext = register_entity_type("vehicle_make")
        entity = create_entity("Tesla", ext)
        result = validate_entity(entity)
        assert result.valid is True

    def test_unknown_type_invalid(self) -> None:
        entity = Entity(
            entity_id=entity_id("Test", "unknown_type"),
            type="unknown_type",
            canonical_name="Test",
        )
        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "invalid_entity_type" for i in result.issues)


class TestConfidenceValidation:
    def test_valid_confidence(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.8),
        )
        result = validate_entity(entity)
        assert result.valid is True

    def test_level_out_of_range(self) -> None:
        conf = _invalid_confidence(level=1.5)
        entity = _entity()
        bad = Entity(
            entity_id=entity.entity_id,
            type=entity.type,
            canonical_name=entity.canonical_name,
            confidence=conf,
        )
        result = validate_entity(bad)
        assert not result.valid
        assert any(i.code == "confidence_level_out_of_range" for i in result.issues)

    def test_level_negative(self) -> None:
        conf = _invalid_confidence(level=-0.1)
        entity = _entity()
        bad = Entity(
            entity_id=entity.entity_id,
            type=entity.type,
            canonical_name=entity.canonical_name,
            confidence=conf,
        )
        result = validate_entity(bad)
        assert not result.valid
        assert any(i.code == "confidence_level_out_of_range" for i in result.issues)

    def test_weight_out_of_range(self) -> None:
        conf = _invalid_confidence(level=0.5, weight=2.0)
        entity = _entity()
        bad = Entity(
            entity_id=entity.entity_id,
            type=entity.type,
            canonical_name=entity.canonical_name,
            confidence=conf,
        )
        result = validate_entity(bad)
        assert not result.valid
        assert any(i.code == "confidence_weight_out_of_range" for i in result.issues)

    def test_weight_negative(self) -> None:
        conf = _invalid_confidence(level=0.5, weight=-0.1)
        entity = _entity()
        bad = Entity(
            entity_id=entity.entity_id,
            type=entity.type,
            canonical_name=entity.canonical_name,
            confidence=conf,
        )
        result = validate_entity(bad)
        assert not result.valid
        assert any(i.code == "confidence_weight_out_of_range" for i in result.issues)

    def test_no_confidence_is_valid(self) -> None:
        entity = _entity()
        assert entity.confidence is None
        result = validate_entity(entity)
        assert result.valid is True

    def test_canonical_confidence_level_out_of_range(self) -> None:
        conf = _invalid_confidence(level=1.5)
        can = _canonical()
        bad = CanonicalEntity(
            canonical_id=can.canonical_id,
            entity_id=can.entity_id,
            type=can.type,
            canonical_name=can.canonical_name,
            confidence=conf,
        )
        result = validate_canonical_entity(bad)
        assert not result.valid
        assert any(i.code == "confidence_level_out_of_range" for i in result.issues)

    def test_canonical_confidence_valid(self) -> None:
        can = _canonical()
        can = CanonicalEntity(
            canonical_id=can.canonical_id,
            entity_id=can.entity_id,
            type=can.type,
            canonical_name=can.canonical_name,
            confidence=EntityConfidence(level=0.7),
        )
        result = validate_canonical_entity(can)
        assert result.valid is True


class TestProvenanceWithReferences:
    def test_supporting_references_valid(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            supporting_references=("ref1", "ref2"),
        )
        result = validate_entity_provenance(prov)
        assert result.valid is True

    def test_supporting_relationships_valid(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            supporting_relationships=("rel1",),
        )
        result = validate_entity_provenance(prov)
        assert result.valid is True

    def test_merge_lineage_valid(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            merge_lineage=("entity_1",),
        )
        result = validate_entity_provenance(prov)
        assert result.valid is True

    def test_confidence_fields_valid(self) -> None:
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
            confidence=0.85, confidence_method="formula",
        )
        result = validate_entity_provenance(prov)
        assert result.valid is True
