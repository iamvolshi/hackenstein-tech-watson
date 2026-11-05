"""Tests for deterministic entity identity.

Identity is a pure function of name and type — no UUIDs, timestamps,
storage location, or Firestore ids (OCME-010 §Identity).
"""

from __future__ import annotations

import hashlib

import pytest

from erie.entities.identity import (
    IDENTITY_HASH_LENGTH,
    canonical_entity_id,
    entity_id,
    entity_identity,
    is_name_stable,
    normalize_alias,
    normalize_name,
)
from erie.entities.models import EntityType


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _truncate(digest: str) -> str:
    return digest[:IDENTITY_HASH_LENGTH]


class TestNormalizeName:
    def test_lowercase(self) -> None:
        assert normalize_name("Hello World") == "hello world"

    def test_strips_whitespace(self) -> None:
        assert normalize_name("  John Smith  ") == "john smith"

    def test_collapses_internal_whitespace(self) -> None:
        assert normalize_name("John  Smith") == "john smith"

    def test_empty_string(self) -> None:
        assert normalize_name("") == ""

    def test_none(self) -> None:
        assert normalize_name(None) == ""

    def test_tabs_and_newlines_collapsed(self) -> None:
        assert normalize_name("John\tSmith\n") == "john smith"

    def test_idempotent(self) -> None:
        assert normalize_name("Hello World") == normalize_name(normalize_name("Hello World"))


class TestNormalizeAlias:
    def test_same_as_name(self) -> None:
        assert normalize_alias("Hello World") == "hello world"

    def test_case_insensitive(self) -> None:
        assert normalize_alias("AGENT 47") == normalize_alias("agent 47")

    def test_whitespace_variants(self) -> None:
        assert normalize_alias("  agent  47  ") == "agent 47"

    def test_empty(self) -> None:
        assert normalize_alias("") == ""

    def test_none(self) -> None:
        assert normalize_alias(None) == ""


class TestIsNameStable:
    @pytest.mark.parametrize("value", [None, "", "   ", "  "])
    def test_unstable(self, value: str | None) -> None:
        assert is_name_stable(value) is False

    def test_stable(self) -> None:
        assert is_name_stable("John Smith") is True

    def test_stable_with_whitespace(self) -> None:
        assert is_name_stable("  John  ") is True


class TestEntityId:
    def test_deterministic(self) -> None:
        eid = entity_id("John Smith", EntityType.PERSON)
        assert eid == entity_id("John Smith", EntityType.PERSON)

    def test_matches_algorithm(self) -> None:
        name = "John Smith"
        payload = f"person:{normalize_name(name)}"
        expected = f"entity_{_truncate(_sha256_hex(payload))}"
        assert entity_id(name, EntityType.PERSON) == expected

    def test_case_insensitive(self) -> None:
        assert entity_id("John Smith", EntityType.PERSON) == entity_id(
            "JOHN SMITH", EntityType.PERSON
        )

    def test_whitespace_insensitive(self) -> None:
        assert entity_id("John  Smith", EntityType.PERSON) == entity_id(
            "John Smith", EntityType.PERSON
        )

    def test_different_types_differ(self) -> None:
        assert entity_id("Acme Corp", EntityType.ORGANIZATION) != entity_id(
            "Acme Corp", EntityType.SYSTEM
        )

    def test_prefix(self) -> None:
        assert entity_id("Test", EntityType.PERSON).startswith("entity_")

    def test_empty_name_does_not_raise(self) -> None:
        # Empty name yields a stable (if useless) id — never raises.
        eid = entity_id("", EntityType.PERSON)
        assert eid.startswith("entity_")
        assert eid == entity_id("", EntityType.PERSON)

    def test_none_name(self) -> None:
        eid = entity_id(None, EntityType.PERSON)
        assert eid.startswith("entity_")


class TestCanonicalEntityId:
    def test_deterministic(self) -> None:
        cid = canonical_entity_id("John Smith", EntityType.PERSON)
        assert cid == canonical_entity_id("John Smith", EntityType.PERSON)

    def test_matches_algorithm(self) -> None:
        name = "John Smith"
        payload = f"{normalize_name(name)}:person"
        expected = f"canonical_{_truncate(_sha256_hex(payload))}"
        assert canonical_entity_id(name, EntityType.PERSON) == expected

    def test_prefix(self) -> None:
        assert canonical_entity_id("Test", EntityType.PERSON).startswith("canonical_")

    def test_same_name_same_type_same_id(self) -> None:
        assert canonical_entity_id("Alice", EntityType.PERSON) == canonical_entity_id(
            "Alice", EntityType.PERSON
        )

    def test_different_type_different_id(self) -> None:
        assert canonical_entity_id("Acme", EntityType.ORGANIZATION) != canonical_entity_id(
            "Acme", EntityType.SYSTEM
        )


class TestEntityIdentity:
    def test_bundles_entity_and_canonical_id(self) -> None:
        ident = entity_identity("John Smith", EntityType.PERSON)
        assert ident.entity_id == entity_id("John Smith", EntityType.PERSON)
        assert ident.canonical_id == canonical_entity_id("John Smith", EntityType.PERSON)

    def test_type_recorded(self) -> None:
        ident = entity_identity("Acme Corp", EntityType.ORGANIZATION)
        assert ident.type == EntityType.ORGANIZATION

    def test_normalized_name_recorded(self) -> None:
        ident = entity_identity("  John  Smith  ", EntityType.PERSON)
        assert ident.normalized_name == "john smith"

    def test_alias_count_default_zero(self) -> None:
        ident = entity_identity("Test", EntityType.PERSON)
        assert ident.alias_count == 0

    def test_alias_count_set(self) -> None:
        ident = entity_identity("Test", EntityType.PERSON, alias_count=3)
        assert ident.alias_count == 3

    def test_immutable(self) -> None:
        ident = entity_identity("Test", EntityType.PERSON)
        with pytest.raises(Exception):
            ident.entity_id = "other"  # type: ignore[misc]
