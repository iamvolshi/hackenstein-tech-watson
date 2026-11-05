"""Tests for relationship domain models — immutability, confidence, extensibility."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import FrozenInstanceError, replace

import pytest

from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipEvidence,
    RelationshipIdentity,
    RelationshipProvenance,
    RelationshipStrength,
    RelationshipType,
    is_valid_relationship_type,
    register_relationship_type,
)

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


class TestImmutability:
    def test_relationship_is_frozen(self) -> None:
        rel = Relationship(
            relationship_id="rel_test",
            source=SRC,
            target=TGT,
            type="supports",
        )
        with pytest.raises(FrozenInstanceError):
            rel.relationship_id = "rel_modified"  # type: ignore[misc]

    def test_canonical_relationship_is_frozen(self) -> None:
        can = CanonicalRelationship(
            canonical_id="canonical_rel_test",
            relationship_id="rel_test",
            source=SRC,
            target=TGT,
            type="supports",
        )
        with pytest.raises(FrozenInstanceError):
            can.canonical_id = "canonical_modified"  # type: ignore[misc]

    def test_endpoint_ref_is_frozen(self) -> None:
        ref = EndpointRef("entity", "e1")
        with pytest.raises(FrozenInstanceError):
            ref.object_id = "modified"  # type: ignore[misc]

    def test_evidence_is_frozen(self) -> None:
        ev = RelationshipEvidence(evidence_ids=("e1",), claim_ids=("c1",))
        with pytest.raises(FrozenInstanceError):
            ev.weight = 0.5  # type: ignore[misc]

    def test_provenance_is_frozen(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        with pytest.raises(FrozenInstanceError):
            prov.origin = "x"  # type: ignore[misc]

    def test_confidence_is_frozen(self) -> None:
        conf = RelationshipConfidence(level=0.8, method="formula")
        with pytest.raises(FrozenInstanceError):
            conf.level = 0.5  # type: ignore[misc]

    def test_identity_is_frozen(self) -> None:
        ident = RelationshipIdentity(
            relationship_id="rel_x",
            canonical_id="canonical_rel_x",
            type="supports",
            direction=RelationshipDirection.FORWARD,
            source_ref=SRC,
            target_ref=TGT,
        )
        with pytest.raises(FrozenInstanceError):
            ident.relationship_id = "rel_y"  # type: ignore[misc]

    def test_str_return_id(self) -> None:
        rel = Relationship(
            relationship_id="rel_test",
            source=SRC,
            target=TGT,
            type="supports",
        )
        assert str(rel) == "rel_test"

    def test_canonical_str_return_id(self) -> None:
        can = CanonicalRelationship(
            canonical_id="canonical_rel_test",
            relationship_id="rel_test",
            source=SRC,
            target=TGT,
            type="supports",
        )
        assert str(can) == "canonical_rel_test"

    def test_endpoint_str_format(self) -> None:
        ref = EndpointRef("entity", "e1")
        assert str(ref) == "entity:e1"

    def test_replace_creates_new_instance(self) -> None:
        rel = Relationship("rel_test", SRC, TGT, "supports")
        rel2 = replace(rel, strength=RelationshipStrength.SUPPORTIVE)
        assert rel2.strength == RelationshipStrength.SUPPORTIVE
        assert rel.strength != RelationshipStrength.SUPPORTIVE


class TestRelationshipConfidence:
    def test_defaults(self) -> None:
        conf = RelationshipConfidence()
        assert conf.level == 1.0
        assert conf.method == "explicit"
        assert conf.evidence_ids == ()
        assert conf.claim_ids == ()
        assert conf.weight == 1.0
        assert conf.sources == ()

    def test_valid_level(self) -> None:
        conf = RelationshipConfidence(level=0.75, method="formula")
        assert conf.level == 0.75
        assert conf.method == "formula"

    def test_level_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            RelationshipConfidence(level=1.5)

    def test_level_negative_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            RelationshipConfidence(level=-0.1)

    def test_weight_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            RelationshipConfidence(level=0.5, weight=1.5)

    def test_weight_zero_valid(self) -> None:
        conf = RelationshipConfidence(level=0.5, weight=0.0)
        assert conf.weight == 0.0

    def test_level_one_valid(self) -> None:
        conf = RelationshipConfidence(level=1.0)
        assert conf.level == 1.0

    def test_level_zero_valid(self) -> None:
        conf = RelationshipConfidence(level=0.0)
        assert conf.level == 0.0


class TestRelationshipProvenance:
    def test_defaults(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        assert prov.derivation_chain == ()
        assert prov.supporting_references == ()
        assert prov.confidence == 1.0
        assert prov.confidence_method == "explicit"
        assert prov.metadata == {}

    def test_supporting_references(self) -> None:
        prov = RelationshipProvenance(
            origin="o",
            creator="c",
            supporting_references=("ref://a", "ref://b"),
        )
        assert prov.supporting_references == ("ref://a", "ref://b")

    def test_all_fields(self) -> None:
        prov = RelationshipProvenance(
            origin="source_a",
            creator="Lestrade",
            derivation_chain=("rel_aaa", "rel_bbb"),
            supporting_references=("http://example.com",),
            confidence=0.8,
            confidence_method="formula",
            metadata={"key": "value"},
        )
        assert prov.origin == "source_a"
        assert prov.creator == "Lestrade"
        assert prov.derivation_chain == ("rel_aaa", "rel_bbb")
        assert prov.supporting_references == ("http://example.com",)
        assert prov.confidence == 0.8
        assert prov.confidence_method == "formula"
        assert prov.metadata == {"key": "value"}


class TestRelationshipModel:
    def test_defaults(self) -> None:
        rel = Relationship("rel_test", SRC, TGT, "supports")
        assert rel.direction == RelationshipDirection.FORWARD
        assert rel.strength == RelationshipStrength.ASSERTIVE
        assert rel.evidence is None
        assert rel.confidence is None
        assert rel.metadata == {}
        assert rel.provenance is None

    def test_with_confidence(self) -> None:
        conf = RelationshipConfidence(level=0.9, method="evidence_weighted")
        rel = Relationship(
            "rel_test", SRC, TGT, "supports", confidence=conf
        )
        assert rel.confidence is conf


class TestCanonicalModel:
    def test_defaults(self) -> None:
        can = CanonicalRelationship(
            "canonical_rel_test", "rel_test", SRC, TGT, "supports"
        )
        assert can.exact_duplicate_of is None
        assert can.revision_group_id is None
        assert can.confidence is None


class TestExtensibilityRegistry:
    def test_register_returns_normalized(self) -> None:
        reg = register_relationship_type("  My Custom Type  ")
        assert reg == "my custom type"

    def test_registered_is_valid(self) -> None:
        reg = register_relationship_type("certainly_infers")
        assert is_valid_relationship_type(reg)

    def test_builtin_still_valid(self) -> None:
        assert is_valid_relationship_type(RelationshipType.SUPPORTS)
        assert is_valid_relationship_type("supports")

    def test_unknown_invalid(self) -> None:
        assert is_valid_relationship_type("not_a_real_type") is False

    @pytest.fixture(autouse=True)
    def _clear_registry(self) -> Generator[None, None, None]:
        from erie.relationships.models import _EXTENSION_REGISTRY

        saved = set(_EXTENSION_REGISTRY)
        _EXTENSION_REGISTRY.clear()
        yield
        _EXTENSION_REGISTRY.clear()
        _EXTENSION_REGISTRY.update(saved)
