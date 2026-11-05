"""Tests for the entity lifecycle (create/add_alias/canonicalize/merge/split/validate).

Pure operations: never mutate; always return new immutable objects. The engine
never generates timestamps — occurred_at is caller-supplied provenance data.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from erie.entities.exceptions import (
    AliasConflictError,
    CanonicalizationError,
    EntityMergeError,
    EntityValidationError,
)
from erie.entities.identity import canonical_entity_id, entity_id
from erie.entities.lifecycle import (
    add_alias,
    append_custody_event,
    attach_provenance,
    canonicalize_entity,
    create_entity,
    create_identity,
    merge_entities,
    update_confidence,
    validate,
)
from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    ChainEntry,
    Entity,
    EntityConfidence,
    EntityProvenance,
    EntityStatus,
    EntityType,
)
from erie.entities.validation import validate_canonical_entity, validate_entity


class TestCreateIdentity:
    def test_returns_entity_and_canonical_id(self) -> None:
        eid, cid = create_identity("Alice", EntityType.PERSON)
        assert eid == entity_id("Alice", EntityType.PERSON)
        assert cid == canonical_entity_id("Alice", EntityType.PERSON)

    def test_empty_name_raises(self) -> None:
        with pytest.raises(Exception):
            create_identity("", EntityType.PERSON)

    def test_none_name_raises(self) -> None:
        with pytest.raises(Exception):
            create_identity(None, EntityType.PERSON)


class TestCreateEntity:
    def test_deterministic_id(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        assert entity.entity_id == entity_id("Alice", EntityType.PERSON)

    def test_id_prefix(self) -> None:
        assert create_entity("Alice", EntityType.PERSON).entity_id.startswith("entity_")

    def test_strips_whitespace(self) -> None:
        entity = create_entity("  Alice  ", EntityType.PERSON)
        assert entity.canonical_name == "Alice"

    def test_default_status_active(self) -> None:
        assert create_entity("Alice", EntityType.PERSON).status == EntityStatus.ACTIVE

    def test_custom_status(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON, status=EntityStatus.RETIRED,
        )
        assert entity.status == EntityStatus.RETIRED

    def test_empty_name_rejected(self) -> None:
        with pytest.raises(EntityValidationError):
            create_entity("", EntityType.PERSON)

    def test_none_name_rejected(self) -> None:
        with pytest.raises(EntityValidationError):
            create_entity(None, EntityType.PERSON)  # type: ignore[arg-type]

    def test_no_provenance_by_default(self) -> None:
        assert create_entity("Alice", EntityType.PERSON).provenance is None

    def test_canonical_name_override(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON, canonical_name="Alicia")
        assert entity.canonical_name == "Alicia"
        assert entity.entity_id == entity_id("Alicia", EntityType.PERSON)

    def test_raw_aliases_built(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON, raw_aliases=("Al", "AJ", "Al"),
        )
        assert len(entity.aliases) == 2
        assert entity.aliases[0].normalized == "al"
        assert entity.aliases[1].normalized == "aj"

    def test_metadata_defaults_empty(self) -> None:
        assert create_entity("Alice", EntityType.PERSON).metadata == {}

    def test_different_type_different_id(self) -> None:
        p = create_entity("Acme", EntityType.PERSON)
        org = create_entity("Acme", EntityType.ORGANIZATION)
        assert p.entity_id != org.entity_id


class TestAddAlias:
    def test_adds_alias(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = add_alias(entity, "Al")
        assert len(result.aliases) == 1
        assert result.aliases[0].normalized == "al"
        assert result.aliases[0].kind == AliasKind.ALIAS

    def test_immutability(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        add_alias(entity, "Al")
        assert len(entity.aliases) == 0

    def test_deduplicates_same_alias(self) -> None:
        entity = add_alias(create_entity("Alice", EntityType.PERSON), "Al")
        with pytest.raises(AliasConflictError):
            add_alias(entity, "AL")

    def test_conflicts_with_canonical_name(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(AliasConflictError):
            add_alias(entity, "Alice")

    def test_custom_kind(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = add_alias(entity, "Johnny", kind=AliasKind.NICKNAME)
        assert result.aliases[0].kind == AliasKind.NICKNAME

    def test_empty_alias_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(EntityValidationError):
            add_alias(entity, "")

    def test_preserves_original_aliases(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        result = add_alias(entity, "Al")
        assert len(result.aliases) == 2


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
        entity = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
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


class TestMergeEntities:
    def test_merges_aliases(self) -> None:
        a = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
        b = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        merged = merge_entities(a, b)
        assert len(merged.aliases) == 2

    def test_deduplicates_on_merge(self) -> None:
        a = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
        b = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al", "AJ"))
        merged = merge_entities(a, b)
        assert len(merged.aliases) == 2

    def test_different_types_rejected(self) -> None:
        a = create_entity("Acme", EntityType.ORGANIZATION)
        b = create_entity("Acme", EntityType.SYSTEM)
        with pytest.raises(EntityMergeError):
            merge_entities(a, b)

    def test_into_target(self) -> None:
        a = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
        b = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        target = create_entity("Alice", EntityType.PERSON, raw_aliases=("Alicia",))
        merged = merge_entities(a, b, into=target)
        assert len(merged.aliases) == 3

    def test_metadata_merged(self) -> None:
        a = create_entity("Alice", EntityType.PERSON, metadata={"a": 1})
        b = create_entity("Alice", EntityType.PERSON, metadata={"b": 2})
        merged = merge_entities(a, b)
        assert merged.metadata["a"] == 1
        assert merged.metadata["b"] == 2

    def test_none_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(EntityMergeError):
            merge_entities(entity, None)  # type: ignore[arg-type]
        with pytest.raises(EntityMergeError):
            merge_entities(None, entity)  # type: ignore[arg-type]

    def test_preserves_target_identity(self) -> None:
        a = create_entity("Alice", EntityType.PERSON, raw_aliases=("Al",))
        b = create_entity("Alice", EntityType.PERSON, raw_aliases=("AJ",))
        merged = merge_entities(a, b)
        assert merged.entity_id == a.entity_id


class TestAppendCustodyEvent:
    def test_immutable_append(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        extended = append_custody_event(entity, stage="identified", actor="system")
        assert entity.provenance is None
        assert extended.provenance is not None
        assert len(extended.provenance.chain_of_custody) == 1

    def test_optional_occurred_at(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)
        extended = append_custody_event(
            entity, stage="identified", actor="system", occurred_at=now,
        )
        assert extended.provenance is not None
        assert extended.provenance.chain_of_custody[0].occurred_at == now

    def test_empty_stage_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(EntityValidationError):
            append_custody_event(entity, stage="  ", actor="system")

    def test_empty_actor_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(EntityValidationError):
            append_custody_event(entity, stage="identified", actor="")

    def test_appends_to_existing_provenance(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        first = append_custody_event(entity, stage="identified", actor="Lestrade")
        second = append_custody_event(first, stage="verified", actor="Mycroft")
        assert first.provenance is not None
        assert second.provenance is not None
        assert len(second.provenance.chain_of_custody) == 2
        assert first.provenance.chain_of_custody[0].stage == "identified"
        assert second.provenance.chain_of_custody[1].stage == "verified"

    def test_preserves_origin(self) -> None:
        prov = EntityProvenance(
            origin="original_source", acquisition_method="extraction",
            chain_of_custody=(ChainEntry(stage="init", actor="system"),),
        )
        entity = create_entity("Alice", EntityType.PERSON, provenance=prov)
        extended = append_custody_event(entity, stage="verified", actor="Lestrade")
        assert extended.provenance is not None
        assert extended.provenance.origin == "original_source"
        assert len(extended.provenance.chain_of_custody) == 2

    def test_strips_stage_and_actor(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        extended = append_custody_event(
            entity, stage="  verified  ", actor="  Lestrade  ",
        )
        assert extended.provenance is not None
        assert extended.provenance.chain_of_custody[0].stage == "verified"
        assert extended.provenance.chain_of_custody[0].actor == "Lestrade"


class TestUpdateConfidence:
    def test_updates_level(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = update_confidence(entity, level=0.75)
        assert result.confidence is not None
        assert result.confidence.level == 0.75

    def test_immutability(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(level=0.5),
        )
        result = update_confidence(entity, level=0.9)
        assert entity.confidence is not None
        assert entity.confidence.level == 0.5
        assert result.confidence is not None
        assert result.confidence.level == 0.9

    def test_creates_confidence_if_none(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = update_confidence(entity, level=0.8, method="formula")
        assert result.confidence is not None
        assert result.confidence.level == 0.8
        assert result.confidence.method == "formula"

    def test_inherits_evidence_ids(self) -> None:
        entity = create_entity(
            "Alice", EntityType.PERSON,
            confidence=EntityConfidence(
                level=0.5, evidence_ids=("e1",), method="formula",
            ),
        )
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.evidence_ids == ("e1",)

    def test_overrides_evidence_ids(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = update_confidence(
            entity, level=0.9, evidence_ids=("new",)
        )
        assert result.confidence is not None
        assert result.confidence.evidence_ids == ("new",)

    def test_overrides_method(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = update_confidence(entity, level=0.9, method="evidence_weighted")
        assert result.confidence is not None
        assert result.confidence.method == "evidence_weighted"

    def test_level_above_one_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(ValueError):
            update_confidence(entity, level=1.5)

    def test_level_below_zero_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        with pytest.raises(ValueError):
            update_confidence(entity, level=-0.1)

    def test_validates_after_update(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = update_confidence(entity, level=0.8)
        assert validate_entity(result).valid is True


class TestAttachProvenance:
    def test_attaches_provenance(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(
            origin="src", acquisition_method="extraction",
        )
        result = attach_provenance(entity, prov)
        assert result.provenance is not None
        assert result.provenance.origin == "src"

    def test_replaces_existing(self) -> None:
        old = EntityProvenance(origin="old", acquisition_method="manual")
        entity = create_entity("Alice", EntityType.PERSON, provenance=old)
        new = EntityProvenance(origin="new", acquisition_method="auto")
        result = attach_provenance(entity, new)
        assert result.provenance is not None
        assert result.provenance.origin == "new"

    def test_immutable(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(origin="src", acquisition_method="extraction")
        attach_provenance(entity, prov)
        assert entity.provenance is None

    def test_invalid_provenance_rejected(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        prov = EntityProvenance(origin="", acquisition_method="extraction")
        with pytest.raises(EntityValidationError):
            attach_provenance(entity, prov)


class TestValidate:
    def test_valid_entity(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        result = validate(entity)
        assert result.valid is True

    def test_invalid_entity(self) -> None:
        entity = Entity(
            entity_id="broken", type=EntityType.PERSON, canonical_name="Alice",
        )
        result = validate(entity)
        assert not result.valid

    def test_valid_canonical(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        result = validate(can)
        assert result.valid is True

    def test_invalid_canonical(self) -> None:
        can = CanonicalEntity(
            canonical_id="broken", entity_id="entity_x",
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = validate(can)
        assert not result.valid

    def test_none_is_invalid(self) -> None:
        result = validate(None)
        assert not result.valid


class TestRoundTrip:
    def test_create_validate_canonicalize(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        can = canonicalize_entity(entity)
        assert validate_entity(entity).valid is True
        assert validate_canonical_entity(can).valid is True

    def test_idempotent_canonicalization(self) -> None:
        entity = create_entity("Alice", EntityType.PERSON)
        first = canonicalize_entity(entity)
        second = canonicalize_entity(entity)
        assert first == second
