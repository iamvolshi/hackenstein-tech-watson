"""Tests for deterministic relationship identity.

Identity is a pure function of endpoints + type + direction — no UUIDs,
timestamps, storage location, or runtime state (OCME-010 §Identity).
"""

from __future__ import annotations

import hashlib
from collections.abc import Generator

import pytest

from erie.relationships.identity import (
    IDENTITY_HASH_LENGTH,
    canonical_relationship_id,
    is_endpoint_stable,
    is_valid_relationship_type,
    normalize_endpoint_id,
    register_relationship_type,
    relationship_id,
    relationship_identity,
)
from erie.relationships.models import (
    EndpointRef,
    RelationshipDirection,
    RelationshipType,
)


def _sha256_prefix(data: str) -> str:
    """Independent reimplementation of the relationship id algorithm."""
    digest = hashlib.sha256(data.encode("utf-8")).hexdigest()
    return digest[:IDENTITY_HASH_LENGTH]


def _endpoint_key(ref: EndpointRef) -> str:
    """Mirror of identity._endpoint_key for assertions."""
    return f"{ref.object_type.lower().strip()}|{normalize_endpoint_id(ref.object_id)}"


def _payload(
    src: EndpointRef,
    tgt: EndpointRef,
    rel_type: str,
    direction: RelationshipDirection,
) -> str:
    return (
        f"{_endpoint_key(src)}|{ _endpoint_key(tgt)}|{rel_type}|{direction.value}"
    )


SRC = EndpointRef(object_type="entity", object_id="entity_abc123")
TGT = EndpointRef(object_type="claim", object_id="claim_def456")
T = RelationshipType.SUPPORTS
DIR = RelationshipDirection.FORWARD


def _expected_rel_id(
    src: EndpointRef = SRC,
    tgt: EndpointRef = TGT,
    rel_type: str = T.value,
    direction: RelationshipDirection = DIR,
) -> str:
    payload = f"{_endpoint_key(src)}|{_endpoint_key(tgt)}|{rel_type}|{direction.value}"
    return f"rel_{_sha256_prefix(payload)}"


def _expected_canonical_id(
    src: EndpointRef = SRC,
    tgt: EndpointRef = TGT,
    rel_type: str = T.value,
    direction: RelationshipDirection = DIR,
) -> str:
    payload = f"{_endpoint_key(src)}|{_endpoint_key(tgt)}|{rel_type}|{direction.value}"
    return f"canonical_rel_{_sha256_prefix(payload)}"


class TestRelationshipId:
    def test_deterministic(self) -> None:
        a = relationship_id(SRC, TGT, T, DIR)
        b = relationship_id(SRC, TGT, T, DIR)
        assert a == b

    def test_matches_algorithm(self) -> None:
        assert relationship_id(SRC, TGT, T, DIR) == _expected_rel_id()

    def test_prefix(self) -> None:
        assert relationship_id(SRC, TGT, T, DIR).startswith("rel_")

    def test_hash_length(self) -> None:
        rid = relationship_id(SRC, TGT, T, DIR)
        suffix = rid[len("rel_"):]
        assert len(suffix) == IDENTITY_HASH_LENGTH

    def test_different_endpoints_differ(self) -> None:
        other = EndpointRef("entity", "entity_other")
        assert relationship_id(SRC, TGT, T, DIR) != relationship_id(other, TGT, T, DIR)
        assert relationship_id(SRC, TGT, T, DIR) != relationship_id(SRC, other, T, DIR)

    def test_different_type_differ(self) -> None:
        assert relationship_id(SRC, TGT, T, DIR) != relationship_id(
            SRC, TGT, RelationshipType.CONTRADICTS, DIR
        )

    def test_different_direction_differ(self) -> None:
        assert relationship_id(SRC, TGT, T, DIR) != relationship_id(
            SRC, TGT, T, RelationshipDirection.BIDIRECTIONAL
        )

    def test_invalid_source_raises(self) -> None:
        with pytest.raises(ValueError, match="source"):
            relationship_id(EndpointRef("", ""), TGT, T, DIR)

    def test_invalid_target_raises(self) -> None:
        with pytest.raises(ValueError, match="target"):
            relationship_id(SRC, EndpointRef("", ""), T, DIR)


class TestCanonicalId:
    def test_deterministic(self) -> None:
        a = canonical_relationship_id(SRC, TGT, T, DIR)
        b = canonical_relationship_id(SRC, TGT, T, DIR)
        assert a == b

    def test_matches_algorithm(self) -> None:
        assert canonical_relationship_id(SRC, TGT, T, DIR) == _expected_canonical_id()

    def test_prefix(self) -> None:
        assert canonical_relationship_id(SRC, TGT, T, DIR).startswith("canonical_rel_")

    def test_rel_and_canonical_share_hash(self) -> None:
        """relationship_id and canonical_id share the same hash stem."""
        rid = relationship_id(SRC, TGT, T, DIR)
        cid = canonical_relationship_id(SRC, TGT, T, DIR)
        # rid = "rel_<hash>",  cid = "canonical_rel_<hash>"
        assert rid[len("rel_"):] == cid[len("canonical_rel_"):]


class TestNormalizeEndpointId:
    def test_lowercase(self) -> None:
        assert normalize_endpoint_id("ABC123") == "abc123"

    def test_strips(self) -> None:
        assert normalize_endpoint_id("  abc  ") == "abc"

    def test_collapses_whitespace(self) -> None:
        assert normalize_endpoint_id("a  b\tc") == "a b c"

    def test_empty(self) -> None:
        assert normalize_endpoint_id("") == ""

    def test_none(self) -> None:
        assert normalize_endpoint_id(None) == ""


class TestNormalizeForIdentity:
    """Normalization must not fork identity."""

    def test_case_insensitive_type(self) -> None:
        upper = EndpointRef("ENTITY", "entity_abc123")
        lower = EndpointRef("entity", "entity_abc123")
        assert relationship_id(upper, TGT, T, DIR) == relationship_id(lower, TGT, T, DIR)

    def test_case_insensitive_id(self) -> None:
        upper = EndpointRef("entity", "ENTITY_ABC123")
        lower = EndpointRef("entity", "entity_abc123")
        assert relationship_id(upper, TGT, T, DIR) == relationship_id(lower, TGT, T, DIR)

    def test_whitespace_insensitive_id(self) -> None:
        spacy = EndpointRef("entity", "  entity_abc123  ")
        tight = EndpointRef("entity", "entity_abc123")
        assert relationship_id(spacy, TGT, T, DIR) == relationship_id(tight, TGT, T, DIR)

    def test_internal_whitespace_collapsed(self) -> None:
        multi = EndpointRef("entity", "a   b")
        single = EndpointRef("entity", "a b")
        assert relationship_id(multi, TGT, T, DIR) == relationship_id(single, TGT, T, DIR)


class TestIsEndpointStable:
    def test_valid(self) -> None:
        assert is_endpoint_stable(EndpointRef("entity", "id1"))

    def test_none(self) -> None:
        assert is_endpoint_stable(None) is False

    def test_empty_type(self) -> None:
        assert is_endpoint_stable(EndpointRef("", "id1")) is False

    def test_empty_id(self) -> None:
        assert is_endpoint_stable(EndpointRef("entity", "")) is False

    def test_whitespace_type(self) -> None:
        assert is_endpoint_stable(EndpointRef("  ", "id1")) is False

    def test_whitespace_id(self) -> None:
        assert is_endpoint_stable(EndpointRef("entity", "  ")) is False


class TestRelationshipIdentity:
    def test_bundles_ids(self) -> None:
        ident = relationship_identity(SRC, TGT, T, DIR)
        assert ident.relationship_id == relationship_id(SRC, TGT, T, DIR)
        assert ident.canonical_id == canonical_relationship_id(SRC, TGT, T, DIR)

    def test_carries_endpoints(self) -> None:
        ident = relationship_identity(SRC, TGT, T, DIR)
        assert ident.source_ref == SRC
        assert ident.target_ref == TGT

    def test_carries_type_and_direction(self) -> None:
        ident = relationship_identity(SRC, TGT, T, DIR)
        assert ident.type == T
        assert ident.direction == DIR

    def test_evidence_count_default_zero(self) -> None:
        ident = relationship_identity(SRC, TGT, T, DIR)
        assert ident.evidence_count == 0

    def test_evidence_count_supplied(self) -> None:
        ident = relationship_identity(SRC, TGT, T, DIR, evidence_count=5)
        assert ident.evidence_count == 5


class TestExtensibleRelationshipType:
    def test_builtin_valid(self) -> None:
        assert is_valid_relationship_type(RelationshipType.SUPPORTS)
        assert is_valid_relationship_type("contradicts")

    def test_registered_valid(self) -> None:
        reg = register_relationship_type("partially_supports")
        assert is_valid_relationship_type(reg)
        assert is_valid_relationship_type("partially_supports")

    def test_unregistered_invalid(self) -> None:
        assert is_valid_relationship_type("bogus_type") is False

    def test_empty_name_rejected(self) -> None:
        with pytest.raises(ValueError):
            register_relationship_type("")

    def test_whitespace_name_normalized(self) -> None:
        reg = register_relationship_type("  Partially Supports  ")
        assert is_valid_relationship_type(reg)
        assert is_valid_relationship_type("partially supports")

    def test_registered_type_in_identity(self) -> None:
        reg = register_relationship_type("temporal_link")
        rid = relationship_id(SRC, TGT, reg, DIR)
        assert rid.startswith("rel_")
        # Deterministic
        assert relationship_id(SRC, TGT, reg, DIR) == rid

    def test_registered_type_normalizes_case(self) -> None:
        reg = register_relationship_type("CUSTOM_EDGE")
        # Register normalizes to lowercase
        assert is_valid_relationship_type("custom_edge")
        assert is_valid_relationship_type(reg)
        assert not is_valid_relationship_type("custom edge")

    @pytest.fixture(autouse=True)
    def _clear_registry(self) -> Generator[None, None, None]:
        from erie.relationships.models import _EXTENSION_REGISTRY

        saved = set(_EXTENSION_REGISTRY)
        _EXTENSION_REGISTRY.clear()
        yield
        _EXTENSION_REGISTRY.clear()
        _EXTENSION_REGISTRY.update(saved)
