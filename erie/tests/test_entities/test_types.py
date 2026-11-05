"""Tests for entity type extensibility (register_entity_type / is_valid_entity_type).

Built-in types are known; registered types become valid at runtime without
modifying engine internals. Mirrors the Relationship Domain extensibility
pattern (OCME-010 §extensibility).
"""

from __future__ import annotations

import pytest

from erie.entities.identity import (
    canonical_entity_id,
    entity_id,
    is_valid_entity_type,
    register_entity_type,
)
from erie.entities.models import EntityType


class TestIsBuiltin:
    @pytest.mark.parametrize(
        "et",
        [
            EntityType.PERSON,
            EntityType.ORGANIZATION,
            EntityType.LOCATION,
            EntityType.CONCEPT,
            EntityType.ARTIFACT,
            EntityType.SYSTEM,
            EntityType.SPECIALIST,
        ],
    )
    def test_builtin_valid(self, et: EntityType) -> None:
        assert is_valid_entity_type(et) is True

    def test_builtin_string_valid(self) -> None:
        assert is_valid_entity_type("person") is True

    def test_builtin_string_case_sensitive(self) -> None:
        assert is_valid_entity_type("PERSON") is False

    def test_unknown_string_invalid(self) -> None:
        assert is_valid_entity_type("cryptocurrency") is False

    def test_empty_string_invalid(self) -> None:
        assert is_valid_entity_type("") is False


class TestRegistration:
    def test_register_new_type(self) -> None:
        ext = register_entity_type("cryptocurrency")
        assert ext == "cryptocurrency"
        assert is_valid_entity_type(ext) is True

    def test_register_normalizes_whitespace(self) -> None:
        ext = register_entity_type("  Crypto  Currency  ")
        assert ext == "crypto currency"
        assert is_valid_entity_type(ext) is True

    def test_register_normalizes_case(self) -> None:
        ext = register_entity_type("Cryptocurrency")
        assert ext == "cryptocurrency"
        assert is_valid_entity_type("cryptocurrency") is True

    def test_register_empty_rejected(self) -> None:
        with pytest.raises(ValueError):
            register_entity_type("")

    def test_register_whitespace_only_rejected(self) -> None:
        with pytest.raises(ValueError):
            register_entity_type("   ")

    def test_register_none_normalizes(self) -> None:
        # str(None) -> "None", which is non-empty and gets registered as "none"
        ext = register_entity_type(None)  # type: ignore[arg-type]
        assert ext == "none"
        assert is_valid_entity_type("none") is True

    def test_register_is_idempotent(self) -> None:
        ext1 = register_entity_type("digital asset")
        ext2 = register_entity_type("  Digital Asset  ")
        assert ext1 == ext2
        assert ext1 == "digital asset"

    def test_register_builtin_does_not_erase_builtin(self) -> None:
        register_entity_type("cryptocurrency")
        assert is_valid_entity_type("person") is True
        assert is_valid_entity_type(EntityType.PERSON) is True

    def test_registered_type_in_identity(self) -> None:
        ext = register_entity_type("crypto_token")
        name = "Bitcoin"
        eid = entity_id(name, ext)
        cid = canonical_entity_id(name, ext)
        assert eid.startswith("entity_")
        assert cid.startswith("canonical_")
        assert eid == entity_id(name, ext)
        assert cid == canonical_entity_id(name, ext)

    def test_registered_type_case_insensitive_identity(self) -> None:
        ext = register_entity_type("crypto_token")
        assert entity_id("Bitcoin", ext) == entity_id("bitcoin", ext)

    def test_different_types_same_name_different_id(self) -> None:
        ext = register_entity_type("vehicle_type")
        eid_builtin = entity_id("Tesla", EntityType.PERSON)
        eid_ext = entity_id("Tesla", ext)
        assert eid_builtin != eid_ext

    def test_registered_type_used_in_create_entity(self) -> None:
        from erie.entities.lifecycle import create_entity

        ext = register_entity_type("crypto_token")
        entity = create_entity("Bitcoin", ext)
        assert entity.type == "crypto_token"
        assert entity.entity_id == entity_id("Bitcoin", ext)

    def test_registered_type_validation_passes(self) -> None:
        from erie.entities.lifecycle import create_entity
        from erie.entities.validation import validate_entity

        ext = register_entity_type("crypto_coin")
        entity = create_entity("Litecoin", ext)
        assert validate_entity(entity).valid is True

    def test_registered_type_validation_fails_for_unknown(self) -> None:
        from erie.entities.models import Entity

        entity = Entity(
            entity_id="entity_abc",
            type="unknown_type_xyz",
            canonical_name="Test",
        )
        from erie.entities.validation import validate_entity

        result = validate_entity(entity)
        assert not result.valid
        assert any(i.code == "invalid_entity_type" for i in result.issues)


class TestEntityTypeProperty:
    def test_builtin_is_builtin(self) -> None:
        assert EntityType.PERSON.is_builtin is True

    def test_all_builtins_are_builtin(self) -> None:
        for member in EntityType:
            assert member.is_builtin is True
