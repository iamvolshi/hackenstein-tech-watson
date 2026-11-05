"""Tests for entity resolution classification."""

from __future__ import annotations

from erie.entities.identity import canonical_entity_id, entity_id
from erie.entities.models import (
    AliasKind,
    CanonicalEntity,
    Entity,
    EntityAlias,
    EntityType,
    ResolutionKind,
)
from erie.entities.resolution import EntityResolution, classify_resolution


class TestClassifyResolution:
    def test_no_existing_is_independent(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(candidate, None)
        assert result.kind == ResolutionKind.INDEPENDENT
        assert result.candidate_id == "e1"
        assert result.canonical_id is None
        assert result.matched_alias is None

    def test_none_candidate_no_existing_is_independent(self) -> None:
        result = classify_resolution(None, None)
        assert result.kind == ResolutionKind.INDEPENDENT

    def test_none_candidate_with_existing(self) -> None:
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e1",
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(None, existing)
        assert result.kind == ResolutionKind.INDEPENDENT
        assert result.candidate_id == ""
        assert result.canonical_id == existing.canonical_id

    def test_entity_id_match_is_duplicate(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e1",
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE
        assert result.canonical_id == "c1"

    def test_same_name_same_type_is_duplicate(self) -> None:
        eid = entity_id("Alice", EntityType.PERSON)
        cid = canonical_entity_id("Alice", EntityType.PERSON)
        candidate = Entity(
            entity_id=eid, type=EntityType.PERSON, canonical_name="Alice",
        )
        existing = CanonicalEntity(
            canonical_id=cid, entity_id=eid,
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE
        assert result.canonical_id == cid

    def test_name_match_different_type_is_contradictory(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Acme Corp",
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.ORGANIZATION, canonical_name="Acme Corp",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.CONTRADICTORY
        assert result.canonical_id == "c1"

    def test_case_insensitive_name_match(self) -> None:
        eid = entity_id("Alice", EntityType.PERSON)
        cid = canonical_entity_id("Alice", EntityType.PERSON)
        candidate = Entity(
            entity_id=eid, type=EntityType.PERSON, canonical_name="ALICE",
        )
        existing = CanonicalEntity(
            canonical_id=cid, entity_id=eid,
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE

    def test_whitespace_insensitive_name_match(self) -> None:
        eid = entity_id("Alice", EntityType.PERSON)
        cid = canonical_entity_id("Alice", EntityType.PERSON)
        candidate = Entity(
            entity_id=eid, type=EntityType.PERSON, canonical_name="  Alice  ",
        )
        existing = CanonicalEntity(
            canonical_id=cid, entity_id=eid,
            type=EntityType.PERSON, canonical_name="Alice",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE

    def test_candidate_alias_matches_existing_canonical_name(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
            aliases=(EntityAlias(alias="Al", kind=AliasKind.ALIAS, normalized="al"),),
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.PERSON, canonical_name="Al",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE
        assert result.matched_alias == "Al"

    def test_existing_alias_matches_candidate_canonical_name(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Al",
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.PERSON, canonical_name="Alice",
            aliases=(EntityAlias(alias="Al", kind=AliasKind.ALIAS, normalized="al"),),
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE
        assert result.matched_alias == "Al"

    def test_cross_alias_match(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
            aliases=(EntityAlias(alias="AJ", kind=AliasKind.ALIAS, normalized="aj"),),
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.PERSON, canonical_name="Alicia",
            aliases=(EntityAlias(alias="AJ", kind=AliasKind.NICKNAME, normalized="aj"),),
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE
        assert result.matched_alias == "AJ"

    def test_no_match_is_independent(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.PERSON, canonical_name="Bob",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.INDEPENDENT
        assert result.canonical_id is None

    def test_case_insensitive_alias_match(self) -> None:
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
            aliases=(EntityAlias(alias="bob", kind=AliasKind.ALIAS, normalized="bob"),),
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.PERSON, canonical_name="Carol",
            aliases=(EntityAlias(alias="BOB", kind=AliasKind.ALIAS, normalized="bob"),),
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.DUPLICATE

    def test_cross_type_alias_match_is_contradictory(self) -> None:
        # A candidate's alias colliding with an existing entity of a different
        # type is a conflict (CONTRADICTORY), not a merge (DUPLICATE) — matching
        # the canonical-name rule for differing types.
        candidate = Entity(
            entity_id="e1", type=EntityType.PERSON, canonical_name="Alice",
            aliases=(EntityAlias(alias="Acme Corp", kind=AliasKind.ALIAS, normalized="acme corp"),),
        )
        existing = CanonicalEntity(
            canonical_id="c1", entity_id="e2",
            type=EntityType.ORGANIZATION, canonical_name="Acme Corp",
        )
        result = classify_resolution(candidate, existing)
        assert result.kind == ResolutionKind.CONTRADICTORY
        assert result.canonical_id == "c1"
        assert result.matched_alias is None


class TestEntityResolution:
    def test_default_canonical_id_is_none(self) -> None:
        resolution = EntityResolution(
            candidate_id="e1",
            kind=ResolutionKind.INDEPENDENT,
        )
        assert resolution.canonical_id is None
        assert resolution.matched_alias is None

    def test_with_canonical_id(self) -> None:
        resolution = EntityResolution(
            candidate_id="e1",
            kind=ResolutionKind.DUPLICATE,
            canonical_id="c1",
            matched_alias="Johnny",
        )
        assert resolution.canonical_id == "c1"
        assert resolution.matched_alias == "Johnny"
