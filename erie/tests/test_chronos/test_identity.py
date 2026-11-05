"""Tests for chronos identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.chronos.exceptions import ChronosIdentityError
from erie.chronos.identity import (
    CHANGE_PREFIX,
    CONCEPT_PREFIX,
    OBJECT_PREFIX,
    ONTOLOGY_PREFIX,
    REGISTRY_PREFIX,
    WORLD_PREFIX,
    canonical_change_id,
    canonical_checksum,
    canonical_concept_id,
    canonical_object_id,
    canonical_ontology_id,
    canonical_registry_id,
    canonical_request_id,
    canonical_world_id,
    is_change_id,
    is_concept_id,
    is_object_id,
    is_ontology_id,
    is_registry_id,
    is_request_id,
    is_world_id,
    normalize_concept_name,
    normalize_object_key,
    normalize_world_name,
    object_identity,
    world_identity,
)
from erie.chronos.models import ChangeKind


class TestNormalization:
    def test_world_name_normalized(self) -> None:
        assert normalize_world_name("  Acme Corp  ") == "acme corp"
        assert normalize_world_name("ACME") == "acme"
        assert normalize_world_name("") == ""
        assert normalize_world_name(None) == ""

    def test_object_key_normalized(self) -> None:
        assert normalize_object_key("  Contract-42  ") == "contract-42"
        assert normalize_object_key("") == ""
        assert normalize_object_key(None) == ""

    def test_concept_name_normalized(self) -> None:
        assert normalize_concept_name(" Business Domain ") == "business domain"
        assert normalize_concept_name("PERSON") == "person"
        assert normalize_concept_name("") == ""
        assert normalize_concept_name(None) == ""


class TestCanonicalWorldId:
    def test_deterministic(self) -> None:
        assert canonical_world_id("Acme") == canonical_world_id("ACME")

    def test_different_names_differ(self) -> None:
        assert canonical_world_id("acme") != canonical_world_id("globex")

    def test_prefix(self) -> None:
        assert canonical_world_id("acme").startswith(WORLD_PREFIX)

    def test_length(self) -> None:
        assert len(canonical_world_id("acme")) == len(WORLD_PREFIX) + 16

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_world_id("")


class TestCanonicalObjectId:
    def test_deterministic(self) -> None:
        world = canonical_world_id("acme")
        assert canonical_object_id(world, "Bakery") == canonical_object_id(world, "bakery")

    def test_scoped_to_world(self) -> None:
        world_a = canonical_world_id("acme")
        world_b = canonical_world_id("globex")
        assert canonical_object_id(world_a, "bakery") != canonical_object_id(
            world_b, "bakery"
        )

    def test_prefix(self) -> None:
        world = canonical_world_id("acme")
        assert canonical_object_id(world, "bakery").startswith(OBJECT_PREFIX)

    def test_rejects_empty_key(self) -> None:
        world = canonical_world_id("acme")
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_object_id(world, "")

    def test_rejects_empty_world(self) -> None:
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_object_id("", "bakery")


class TestCanonicalChangeId:
    def test_deterministic(self) -> None:
        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_change_id(obj, 2, ChangeKind.UPDATED) == canonical_change_id(
            obj, 2, ChangeKind.UPDATED
        )

    def test_kind_sensitive(self) -> None:
        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_change_id(obj, 1, ChangeKind.ADMITTED) != canonical_change_id(
            obj, 1, ChangeKind.SYNCED
        )

    def test_version_sensitive(self) -> None:
        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_change_id(obj, 1, ChangeKind.UPDATED) != canonical_change_id(
            obj, 2, ChangeKind.UPDATED
        )

    def test_prefix(self) -> None:
        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_change_id(obj, 1, ChangeKind.ADMITTED).startswith(CHANGE_PREFIX)

    def test_rejects_invalid_kind(self) -> None:
        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        with pytest.raises(ChronosIdentityError, match="invalid"):
            canonical_change_id(obj, 1, "bogus")  # type: ignore[arg-type]


class TestCanonicalConceptId:
    def test_deterministic(self) -> None:
        assert canonical_concept_id("Person") == canonical_concept_id("person")

    def test_prefix(self) -> None:
        assert canonical_concept_id("person").startswith(CONCEPT_PREFIX)

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_concept_id("")


class TestCanonicalOntologyId:
    def test_deterministic(self) -> None:
        assert canonical_ontology_id("Chronos") == canonical_ontology_id("chronos")

    def test_prefix(self) -> None:
        assert canonical_ontology_id("chronos").startswith(ONTOLOGY_PREFIX)

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_ontology_id("")


class TestCanonicalChecksum:
    def test_full_digest(self) -> None:
        assert len(canonical_checksum("hello")) == 64

    def test_deterministic(self) -> None:
        assert canonical_checksum("hello") == canonical_checksum("hello")

    def test_content_sensitive(self) -> None:
        assert canonical_checksum("hello") != canonical_checksum("world")

    def test_empty_content(self) -> None:
        assert canonical_checksum("") == canonical_checksum(None)


class TestCanonicalRegistryId:
    def test_deterministic(self) -> None:
        world = canonical_world_id("acme")
        assert canonical_registry_id(world) == canonical_registry_id(world)

    def test_scoped_to_world(self) -> None:
        assert canonical_registry_id(canonical_world_id("acme")) != canonical_registry_id(
            canonical_world_id("globex")
        )

    def test_prefix(self) -> None:
        assert canonical_registry_id(canonical_world_id("acme")).startswith(
            REGISTRY_PREFIX
        )

    def test_rejects_empty_world(self) -> None:
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_registry_id("")


class TestCanonicalRequestId:
    def test_deterministic(self) -> None:
        from erie.chronos.models import ExpansionReason

        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_request_id(
            world, obj, ExpansionReason.INVESTIGATION
        ) == canonical_request_id(world, obj, ExpansionReason.INVESTIGATION)

    def test_identical_requests_collapse(self) -> None:
        from erie.chronos.models import ExpansionReason

        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_request_id(
            world, obj, ExpansionReason.INVESTIGATION
        ) == canonical_request_id(world, obj, ExpansionReason.INVESTIGATION)
        assert canonical_request_id(
            world, obj, ExpansionReason.INVESTIGATION
        ) != canonical_request_id(world, obj, ExpansionReason.SYNCHRONIZATION)

    def test_prefix(self) -> None:
        from erie.chronos.models import ExpansionReason

        world = canonical_world_id("acme")
        obj = canonical_object_id(world, "bakery")
        assert canonical_request_id(world, obj, ExpansionReason.INVESTIGATION).startswith(
            "request_"
        )

    def test_rejects_empty_arguments(self) -> None:
        from erie.chronos.models import ExpansionReason

        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_request_id("", "object_1", ExpansionReason.INVESTIGATION)
        with pytest.raises(ChronosIdentityError, match="required"):
            canonical_request_id("world_1", "", ExpansionReason.INVESTIGATION)


class TestIsIds:
    def test_world_prefix(self) -> None:
        assert is_world_id("world_abc")
        assert not is_world_id("object_abc")
        assert not is_world_id("")
        assert not is_world_id(None)

    def test_object_prefix(self) -> None:
        assert is_object_id("object_abc")
        assert not is_object_id("world_abc")
        assert not is_object_id("")
        assert not is_object_id(None)

    def test_change_prefix(self) -> None:
        assert is_change_id("change_abc")
        assert not is_change_id("object_abc")
        assert not is_change_id("")
        assert not is_change_id(None)

    def test_concept_prefix(self) -> None:
        assert is_concept_id("concept_abc")
        assert not is_concept_id("object_abc")
        assert not is_concept_id("")
        assert not is_concept_id(None)

    def test_ontology_prefix(self) -> None:
        assert is_ontology_id("ontology_abc")
        assert not is_concept_id("ontology_abc")
        assert not is_ontology_id("")
        assert not is_ontology_id(None)

    def test_registry_prefix(self) -> None:
        assert is_registry_id("registry_abc")
        assert not is_registry_id("world_abc")
        assert not is_registry_id("")
        assert not is_registry_id(None)

    def test_request_prefix(self) -> None:
        assert is_request_id("request_abc")
        assert not is_request_id("registry_abc")
        assert not is_request_id("")
        assert not is_request_id(None)


class TestIdentityBundles:
    def test_world_identity(self) -> None:
        identity = world_identity("Acme Corp")
        assert identity.world_name == "acme corp"
        assert identity.world_id == canonical_world_id("acme corp")
        assert identity.schema_version == 1

    def test_world_identity_reproducible(self) -> None:
        assert world_identity("acme") == world_identity("acme")

    def test_object_identity(self) -> None:
        world = canonical_world_id("acme")
        identity = object_identity(world, "Bakery")
        assert identity.object_key == "bakery"
        assert identity.world_id == world
        assert identity.object_id == canonical_object_id(world, "bakery")

    def test_object_identity_reproducible(self) -> None:
        world = canonical_world_id("acme")
        assert object_identity(world, "bakery") == object_identity(world, "bakery")
