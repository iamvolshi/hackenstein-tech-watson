"""Tests for relationship-domain validation (engine invariants only)."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import FrozenInstanceError

import pytest

from erie.relationships.identity import register_relationship_type, relationship_id
from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipEvidence,
    RelationshipProvenance,
    RelationshipStrength,
    RelationshipType,
)
from erie.relationships.validation import (
    validate_canonical_relationship,
    validate_endpoint,
    validate_relationship,
    validate_relationship_provenance,
)

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


def _rel(**overrides: object) -> Relationship:
    rid = overrides.pop(
        "relationship_id",
        relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD),
    )
    defaults: dict[str, object] = dict(
        relationship_id=rid,
        source=SRC,
        target=TGT,
        type="supports",
        direction=RelationshipDirection.FORWARD,
        strength=RelationshipStrength.ASSERTIVE,
        evidence=None,
        confidence=None,
        metadata={},
        provenance=None,
    )
    defaults.update(overrides)
    return Relationship(**defaults)  # type: ignore[arg-type]


def _valid_rel() -> Relationship:
    return _rel()


class TestValidateEndpoint:
    def test_valid(self) -> None:
        result = validate_endpoint(SRC)
        assert result.valid is True
        assert result.issues == ()

    def test_none_invalid(self) -> None:
        result = validate_endpoint(None)
        assert not result.valid
        assert any(i.code == "missing_endpoint" for i in result.issues)

    def test_empty_type(self) -> None:
        ref = EndpointRef("", "c1")
        result = validate_endpoint(ref)
        assert not result.valid
        assert any(i.code == "missing_endpoint_type" for i in result.issues)

    def test_empty_id(self) -> None:
        ref = EndpointRef("entity", "")
        result = validate_endpoint(ref)
        assert not result.valid
        assert any(i.code == "missing_endpoint_id" for i in result.issues)

    def test_whitespace_type(self) -> None:
        ref = EndpointRef("  ", "c1")
        result = validate_endpoint(ref)
        assert not result.valid

    def test_whitespace_id(self) -> None:
        ref = EndpointRef("entity", "  ")
        result = validate_endpoint(ref)
        assert not result.valid


class TestValidateRelationship:
    def test_valid(self) -> None:
        result = validate_relationship(_valid_rel())
        assert result.valid is True
        assert result.issues == ()

    def test_none_invalid(self) -> None:
        result = validate_relationship(None)
        assert not result.valid
        assert any(i.code == "missing_relationship" for i in result.issues)

    def test_missing_relationship_id(self) -> None:
        rel = _rel(relationship_id="")
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "invalid_relationship_id" for i in result.issues)

    def test_id_prefix_required(self) -> None:
        rel = _rel(relationship_id="not_a_rel_id")
        result = validate_relationship(rel)
        assert not result.valid

    def test_invalid_relationship_id_prefix(self) -> None:
        rel = _rel(relationship_id="canonical_rel_test")
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "invalid_relationship_id" for i in result.issues)

    def test_identity_mismatch(self) -> None:
        tampered = _rel(relationship_id="rel_wrong_hash")
        result = validate_relationship(tampered)
        assert not result.valid
        assert any(i.code == "relationship_id_mismatch" for i in result.issues)

    def test_self_loop_forward_rejected(self) -> None:
        same = EndpointRef("entity", "e1")
        rel = _rel(
            source=same,
            target=same,
            relationship_id="rel_test",
        )
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "self_loop" for i in result.issues)

    def test_self_loop_bidirectional_allowed(self) -> None:
        same = EndpointRef("entity", "e1")
        rid = relationship_id(
            same, same, "duplicates", RelationshipDirection.BIDIRECTIONAL
        )
        rel = Relationship(
            relationship_id=rid,
            source=same,
            target=same,
            type="duplicates",
            direction=RelationshipDirection.BIDIRECTIONAL,
        )
        result = validate_relationship(rel)
        assert result.valid is True

    def test_invalid_type(self) -> None:
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        rel = Relationship(rid, SRC, TGT, "bogus_type")
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "invalid_type" for i in result.issues)

    def test_valid_builtin_type(self) -> None:
        for t in (
            RelationshipType.SUPPORTS,
            RelationshipType.CONTRADICTS,
            RelationshipType.DERIVED_FROM,
            "supports",
            "contradicts",
        ):
            rid = relationship_id(SRC, TGT, str(t), RelationshipDirection.FORWARD)
            rel = Relationship(rid, SRC, TGT, str(t))
            assert validate_relationship(rel).valid

    def test_registered_type_valid(self) -> None:
        reg = register_relationship_type("temporal_link")
        rid = relationship_id(SRC, TGT, reg, RelationshipDirection.FORWARD)
        rel = Relationship(rid, SRC, TGT, reg)
        result = validate_relationship(rel)
        assert result.valid is True

    def test_weight_valid(self) -> None:
        ev = RelationshipEvidence(weight=0.5)
        rel = _rel(evidence=ev)
        assert validate_relationship(rel).valid

    def test_weight_out_of_range(self) -> None:
        ev = RelationshipEvidence(weight=1.5)
        rel = _rel(evidence=ev)
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "weight_out_of_range" for i in result.issues)

    def test_confidence_level_valid(self) -> None:
        conf = RelationshipConfidence(level=0.8)
        rel = _rel(confidence=conf)
        assert validate_relationship(rel).valid

    def test_confidence_level_out_of_range(self) -> None:
        conf = object.__new__(RelationshipConfidence)
        conf.__dict__["level"] = 1.5
        conf.__dict__["method"] = "explicit"
        conf.__dict__["evidence_ids"] = ()
        conf.__dict__["claim_ids"] = ()
        conf.__dict__["weight"] = 1.0
        conf.__dict__["sources"] = ()
        conf.__dict__["metadata"] = {}
        rel = Relationship(
            relationship_id=_rel().relationship_id,
            source=SRC,
            target=TGT,
            type="supports",
            confidence=conf,
        )
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "confidence_level_out_of_range" for i in result.issues)

    def test_confidence_weight_out_of_range(self) -> None:
        conf = object.__new__(RelationshipConfidence)
        conf.__dict__["level"] = 0.5
        conf.__dict__["method"] = "explicit"
        conf.__dict__["evidence_ids"] = ()
        conf.__dict__["claim_ids"] = ()
        conf.__dict__["weight"] = 2.0
        conf.__dict__["sources"] = ()
        conf.__dict__["metadata"] = {}
        rel = Relationship(
            relationship_id=_rel().relationship_id,
            source=SRC,
            target=TGT,
            type="supports",
            confidence=conf,
        )
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "confidence_weight_out_of_range" for i in result.issues)

    def test_invalid_direction(self) -> None:
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        rel = Relationship(
            relationship_id=rid,
            source=SRC,
            target=TGT,
            type="supports",
            direction="bogus",  # type: ignore[arg-type]
        )
        result = validate_relationship(rel)
        assert not result.valid
        assert any(i.code == "invalid_direction" for i in result.issues)

    def test_invalid_strength(self) -> None:
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        rel = Relationship(
            relationship_id=rid,
            source=SRC,
            target=TGT,
            type="supports",
            strength="bogus",  # type: ignore[arg-type]
        )
        result = validate_relationship(rel)
        assert not result.valid


class TestValidateCanonicalRelationship:
    def _canonical(self, **overrides: object) -> CanonicalRelationship:
        rid = overrides.pop("relationship_id", relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD))
        cid = overrides.pop("canonical_id", "canonical_rel_test")
        defaults: dict[str, object] = dict(
            canonical_id=cid,
            relationship_id=rid,
            source=SRC,
            target=TGT,
            type="supports",
            direction=RelationshipDirection.FORWARD,
            strength=RelationshipStrength.ASSERTIVE,
            evidence=None,
            confidence=None,
            exact_duplicate_of=None,
            revision_group_id=None,
            metadata={},
            provenance=None,
        )
        defaults.update(overrides)
        return CanonicalRelationship(**defaults)  # type: ignore[arg-type]

    def _valid_canonical(self) -> CanonicalRelationship:
        rid = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        from erie.relationships.identity import canonical_relationship_id as cid_fn

        return self._canonical(
            relationship_id=rid,
            canonical_id=cid_fn(SRC, TGT, "supports", RelationshipDirection.FORWARD),
        )

    def test_valid(self) -> None:
        result = validate_canonical_relationship(self._valid_canonical())
        assert result.valid is True

    def test_none_invalid(self) -> None:
        result = validate_canonical_relationship(None)
        assert not result.valid
        assert any(i.code == "missing_canonical_relationship" for i in result.issues)

    def test_missing_canonical_id_prefix(self) -> None:
        can = self._canonical(canonical_id="not_canonical")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_canonical_id" for i in result.issues)

    def test_canonical_id_mismatch(self) -> None:
        can = self._canonical(canonical_id="canonical_rel_wrong")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)

    def test_invalid_relationship_id(self) -> None:
        can = self._canonical(relationship_id="entity_test")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_relationship_id" for i in result.issues)

    def test_self_duplicate(self) -> None:
        valid = self._valid_canonical()
        can = self._canonical(
            canonical_id=valid.canonical_id,
            exact_duplicate_of=valid.canonical_id,
        )
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "self_duplicate" for i in result.issues)

    def test_invalid_duplicate_of(self) -> None:
        can = self._canonical(exact_duplicate_of="not_canonical")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_duplicate_of" for i in result.issues)

    def test_invalid_type(self) -> None:
        can = self._canonical(type="bogus_type")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_type" for i in result.issues)

    def test_evidence_weight_out_of_range(self) -> None:
        # A canonical relationship carrying evidence with an out-of-range
        # weight must be invalid (validate_relationship enforces the same).
        can = self._canonical(
            evidence=RelationshipEvidence(evidence_ids=(), claim_ids=(), weight=1.5)
        )
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "weight_out_of_range" for i in result.issues)

    def test_confidence_level_out_of_range(self) -> None:
        conf = object.__new__(RelationshipConfidence)
        conf.__dict__["level"] = 1.5
        conf.__dict__["method"] = "explicit"
        conf.__dict__["evidence_ids"] = ()
        conf.__dict__["claim_ids"] = ()
        conf.__dict__["weight"] = 1.0
        conf.__dict__["sources"] = ()
        conf.__dict__["metadata"] = {}
        can = self._canonical(confidence=conf)
        result = validate_canonical_relationship(can)
        assert not result.valid

    def test_invalid_direction(self) -> None:
        can = self._canonical(direction="garbage")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_direction" for i in result.issues)

    def test_invalid_strength(self) -> None:
        can = self._canonical(strength="garbage")
        result = validate_canonical_relationship(can)
        assert not result.valid
        assert any(i.code == "invalid_strength" for i in result.issues)


class TestValidateProvenance:
    def test_none_is_valid(self) -> None:
        assert validate_relationship_provenance(None).valid is True

    def test_valid(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        result = validate_relationship_provenance(prov)
        assert result.valid is True
        assert result.issues == ()

    def test_missing_origin(self) -> None:
        prov = RelationshipProvenance(origin="", creator="c")
        result = validate_relationship_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)

    def test_missing_creator(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="")
        result = validate_relationship_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_creator" for i in result.issues)

    def test_whitespace_origin(self) -> None:
        prov = RelationshipProvenance(origin="  ", creator="c")
        result = validate_relationship_provenance(prov)
        assert not result.valid

    def test_confidence_out_of_range(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c", confidence=1.5)
        result = validate_relationship_provenance(prov)
        assert not result.valid
        assert any(i.code == "confidence_out_of_range" for i in result.issues)

    def test_confidence_negative(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c", confidence=-0.1)
        result = validate_relationship_provenance(prov)
        assert not result.valid

    def test_confidence_valid_bounds(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c", confidence=0.0)
        assert validate_relationship_provenance(prov).valid
        prov2 = RelationshipProvenance(origin="o", creator="c", confidence=1.0)
        assert validate_relationship_provenance(prov2).valid

    def test_empty_derivation_chain_entry(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c", derivation_chain=("rel_a", "", "rel_b")
        )
        result = validate_relationship_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_derivation_ref" for i in result.issues)

    def test_valid_derivation_chain(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c", derivation_chain=("rel_a", "rel_b")
        )
        result = validate_relationship_provenance(prov)
        assert result.valid


class TestValidationResultImmutability:
    def test_frozen(self) -> None:
        result = validate_relationship_provenance(None)
        with pytest.raises(FrozenInstanceError):
            result.valid = False  # type: ignore[misc]

    def test_bool_protocol(self) -> None:
        result = validate_relationship_provenance(None)
        assert bool(result) is True

    def test_fail_helper(self) -> None:
        result = validate_endpoint(None)
        assert not result


@pytest.fixture(autouse=True)
def _clear_registry() -> Generator[None, None, None]:
    from erie.relationships.models import _EXTENSION_REGISTRY

    saved = set(_EXTENSION_REGISTRY)
    _EXTENSION_REGISTRY.clear()
    yield
    _EXTENSION_REGISTRY.clear()
    _EXTENSION_REGISTRY.update(saved)
