"""Tests for relationship lifecycle operations.

Pure operations: never mutate; always return new immutable objects.
"""

from __future__ import annotations

import pytest

from erie.relationships.exceptions import (
    CanonicalizationError,
    InvalidEndpointError,
    RelationshipValidationError,
)
from erie.relationships.identity import (
    canonical_relationship_id,
    relationship_id,
)
from erie.relationships.lifecycle import (
    attach_evidence,
    attach_provenance,
    canonicalize_relationship,
    create_relationship,
    create_relationship_identity,
    reverse_relationship,
    update_confidence,
)
from erie.relationships.models import (
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipProvenance,
    RelationshipStrength,
    RelationshipType,
)

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


def _rel(
    source: EndpointRef = SRC,
    target: EndpointRef = TGT,
    rel_type: str = "supports",
    **kw: object,
) -> Relationship:
    return create_relationship(source, target, rel_type, **kw)  # type: ignore[arg-type]


class TestCreateRelationshipIdentity:
    def test_deterministic_id(self) -> None:
        ident = create_relationship_identity(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        expected = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        assert ident == expected

    def test_invalid_source_raises_identity_error(self) -> None:
        from erie.relationships.exceptions import RelationshipIdentityError

        with pytest.raises(RelationshipIdentityError):
            create_relationship_identity(
                EndpointRef("", ""), TGT, "supports", RelationshipDirection.FORWARD
            )


class TestCreateRelationship:
    def test_deterministic_id(self) -> None:
        rel = _rel()
        expected = relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        assert rel.relationship_id == expected

    def test_defaults(self) -> None:
        rel = _rel()
        assert rel.direction == RelationshipDirection.FORWARD
        assert rel.strength == RelationshipStrength.ASSERTIVE
        assert rel.evidence is not None
        assert rel.provenance is None

    def test_custom_direction(self) -> None:
        rel = _rel(direction=RelationshipDirection.BIDIRECTIONAL)
        assert rel.direction == RelationshipDirection.BIDIRECTIONAL

    def test_custom_strength(self) -> None:
        rel = _rel(strength=RelationshipStrength.SUPPORTIVE)
        assert rel.strength == RelationshipStrength.SUPPORTIVE

    def test_evidence_attached(self) -> None:
        rel = _rel(
            evidence_ids=("e1", "e2"),
            claim_ids=("c1",),
            weight=0.8,
        )
        assert rel.evidence is not None
        assert rel.evidence.evidence_ids == ("e1", "e2")
        assert rel.evidence.claim_ids == ("c1",)
        assert rel.evidence.weight == 0.8

    def test_confidence_attached(self) -> None:
        conf = RelationshipConfidence(level=0.9, method="formula")
        rel = _rel(confidence=conf)
        assert rel.confidence is conf

    def test_metadata_attached(self) -> None:
        rel = _rel(metadata={"key": "val"})
        assert rel.metadata == {"key": "val"}

    def test_provenance_attached(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        rel = _rel(provenance=prov)
        assert rel.provenance is prov

    def test_invalid_source_raises(self) -> None:
        with pytest.raises(InvalidEndpointError):
            create_relationship(EndpointRef("", ""), TGT, "supports")

    def test_invalid_target_raises(self) -> None:
        with pytest.raises(InvalidEndpointError):
            create_relationship(SRC, EndpointRef("", ""), "supports")

    def test_self_loop_rejected(self) -> None:
        same = EndpointRef("entity", "e1")
        with pytest.raises(InvalidEndpointError, match="self-loop"):
            create_relationship(same, same, "supports")

    def test_self_loop_allowed(self) -> None:
        same = EndpointRef("entity", "e1")
        rel = create_relationship(same, same, "supports", allow_self_loop=True)
        assert rel.relationship_id == relationship_id(
            same, same, "supports", RelationshipDirection.FORWARD
        )

    def test_invalid_type_rejected(self) -> None:
        with pytest.raises(RelationshipValidationError):
            create_relationship(SRC, TGT, "bogus_type")

    def test_registered_type_accepted(self) -> None:
        from erie.relationships.models import register_relationship_type

        reg = register_relationship_type("custom_edge")
        rel = create_relationship(SRC, TGT, reg)
        assert rel.type == reg

    def test_str_enum_type_accepted(self) -> None:
        rel = create_relationship(SRC, TGT, RelationshipType.SUPPORTS)
        assert rel.type == "supports"


class TestReverseRelationship:
    def test_swaps_endpoints(self) -> None:
        rel = _rel()
        rev = reverse_relationship(rel)
        assert rev.source == TGT
        assert rev.target == SRC

    def test_new_id_computed(self) -> None:
        rel = _rel()
        rev = reverse_relationship(rel)
        expected = relationship_id(TGT, SRC, "supports", RelationshipDirection.FORWARD)
        assert rev.relationship_id == expected

    def test_type_preserved(self) -> None:
        rel = _rel()
        rev = reverse_relationship(rel)
        assert rev.type == rel.type

    def test_strength_preserved(self) -> None:
        rel = _rel(strength=RelationshipStrength.CONTRADICTORY)
        rev = reverse_relationship(rel)
        assert rev.strength == RelationshipStrength.CONTRADICTORY

    def test_evidence_preserved(self) -> None:
        rel = _rel(evidence_ids=("e1",), claim_ids=("c1",), weight=0.7)
        rev = reverse_relationship(rel)
        assert rev.evidence == rel.evidence

    def test_confidence_preserved(self) -> None:
        conf = RelationshipConfidence(level=0.8, method="formula")
        rel = _rel(confidence=conf)
        rev = reverse_relationship(rel)
        assert rev.confidence is conf

    def test_original_unmodified(self) -> None:
        rel = _rel()
        original_id = rel.relationship_id
        reverse_relationship(rel)
        assert rel.relationship_id == original_id
        assert rel.source == SRC  # unchanged

    def test_none_raises(self) -> None:
        with pytest.raises(RelationshipValidationError):
            reverse_relationship(None)  # type: ignore[arg-type]

    def test_bidirectional_reverse_produces_same_id(self) -> None:
        same_a = EndpointRef("entity", "a")
        same_b = EndpointRef("claim", "b")
        rel = create_relationship(
            same_a, same_b, "duplicates",
            direction=RelationshipDirection.BIDIRECTIONAL,
            allow_self_loop=True,
        )
        rev = reverse_relationship(rel)
        # For bidirectional duplicates, swapping still gives same id
        assert rev.relationship_id == rel.relationship_id


class TestCanonicalizeRelationship:
    def test_produces_canonical_id(self) -> None:
        rel = _rel()
        can = canonicalize_relationship(rel)
        expected = canonical_relationship_id(SRC, TGT, "supports", RelationshipDirection.FORWARD)
        assert can.canonical_id == expected
        assert can.canonical_id.startswith("canonical_rel_")

    def test_preserves_fields(self) -> None:
        rel = _rel(strength=RelationshipStrength.SUPPORTIVE, evidence_ids=("e1",))
        can = canonicalize_relationship(rel)
        assert can.source == SRC
        assert can.target == TGT
        assert can.type == "supports"
        assert can.direction == RelationshipDirection.FORWARD
        assert can.strength == RelationshipStrength.SUPPORTIVE
        assert can.evidence == rel.evidence
        assert can.relationship_id == rel.relationship_id

    def test_confidence_preserved(self) -> None:
        conf = RelationshipConfidence(level=0.9, method="formula")
        rel = _rel(confidence=conf)
        can = canonicalize_relationship(rel)
        assert can.confidence is conf

    def test_invalid_relationship_raises(self) -> None:
        bad = Relationship(
            relationship_id="rel_bad",
            source=SRC,
            target=TGT,
            type="bogus_type",
        )
        with pytest.raises(CanonicalizationError):
            canonicalize_relationship(bad)

    def test_none_raises(self) -> None:
        with pytest.raises(CanonicalizationError):
            canonicalize_relationship(None)  # type: ignore[arg-type]

    def test_duplicate_of_recorded(self) -> None:
        rel = _rel()
        can = canonicalize_relationship(rel, is_duplicate_of="canonical_rel_other")
        assert can.exact_duplicate_of == "canonical_rel_other"

    def test_invalid_duplicate_of_raises(self) -> None:
        rel = _rel()
        with pytest.raises(CanonicalizationError):
            canonicalize_relationship(rel, is_duplicate_of="not_canonical")

    def test_self_duplicate_raises(self) -> None:
        rel = _rel()
        can = canonicalize_relationship(rel)
        with pytest.raises(CanonicalizationError):
            canonicalize_relationship(rel, is_duplicate_of=can.canonical_id)

    def test_revision_group_id_recorded(self) -> None:
        rel = _rel()
        can = canonicalize_relationship(rel, revision_group_id="group_1")
        assert can.revision_group_id == "group_1"

    def test_canonicalize_idempotent(self) -> None:
        rel = _rel()
        first = canonicalize_relationship(rel)
        second = canonicalize_relationship(rel)
        assert first.canonical_id == second.canonical_id

    def test_same_relationship_same_canonical(self) -> None:
        rel_a = _rel()
        rel_b = _rel()
        assert canonicalize_relationship(rel_a).canonical_id == canonicalize_relationship(rel_b).canonical_id

    def test_metadata_overrides(self) -> None:
        rel = _rel(metadata={"original": True})
        can = canonicalize_relationship(rel, metadata={"override": True})
        assert can.metadata == {"override": True}

    def test_provenance_from_rel_when_not_supplied(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        rel = _rel(provenance=prov)
        can = canonicalize_relationship(rel)
        assert can.provenance is prov

    def test_provenance_override(self) -> None:
        prov_a = RelationshipProvenance(origin="o1", creator="c1")
        prov_b = RelationshipProvenance(origin="o2", creator="c2")
        rel = _rel(provenance=prov_a)
        can = canonicalize_relationship(rel, provenance=prov_b)
        assert can.provenance is prov_b


class TestAttachProvenance:
    def test_attaches(self) -> None:
        rel = _rel()
        prov = RelationshipProvenance(origin="o", creator="c")
        attached = attach_provenance(rel, prov)
        assert attached.provenance is prov

    def test_original_unmodified(self) -> None:
        rel = _rel()
        prov = RelationshipProvenance(origin="o", creator="c")
        attach_provenance(rel, prov)
        assert rel.provenance is None

    def test_preserves_identity(self) -> None:
        rel = _rel()
        prov = RelationshipProvenance(origin="o", creator="c")
        attached = attach_provenance(rel, prov)
        assert attached.relationship_id == rel.relationship_id

    def test_invalid_provenance_rejected(self) -> None:
        rel = _rel()
        prov = RelationshipProvenance(origin="", creator="")
        with pytest.raises(RelationshipValidationError):
            attach_provenance(rel, prov)


class TestAttachEvidence:
    def test_attaches_new(self) -> None:
        rel = _rel()
        attached = attach_evidence(rel, evidence_ids=("e1",), claim_ids=("c1",), weight=0.8)
        assert attached.evidence is not None
        assert attached.evidence.evidence_ids == ("e1",)
        assert attached.evidence.claim_ids == ("c1",)
        assert attached.evidence.weight == 0.8

    def test_merges_existing(self) -> None:
        rel = _rel(evidence_ids=("e1",), claim_ids=("c1",), weight=0.5)
        attached = attach_evidence(rel, evidence_ids=("e2",), claim_ids=("c2",))
        assert attached.evidence is not None
        assert "e1" in attached.evidence.evidence_ids
        assert "e2" in attached.evidence.evidence_ids
        assert "c1" in attached.evidence.claim_ids
        assert "c2" in attached.evidence.claim_ids

    def test_dedup_on_merge(self) -> None:
        rel = _rel(evidence_ids=("e1",), claim_ids=("c1",))
        attached = attach_evidence(rel, evidence_ids=("e1",), claim_ids=("c1",))
        assert attached.evidence is not None
        assert len(attached.evidence.evidence_ids) == 1
        assert len(attached.evidence.claim_ids) == 1

    def test_weight_replaces(self) -> None:
        rel = _rel(evidence_ids=("e1",), weight=0.5)
        attached = attach_evidence(rel, weight=0.9)
        assert attached.evidence is not None
        assert attached.evidence.weight == 0.9

    def test_original_unmodified(self) -> None:
        rel = _rel(evidence_ids=("e1",), weight=0.5)
        original_weight = rel.evidence.weight if rel.evidence else None
        attach_evidence(rel, evidence_ids=("e2",), weight=0.9)
        assert rel.evidence is not None
        assert rel.evidence.weight == original_weight
        assert "e2" not in rel.evidence.evidence_ids


class TestUpdateConfidence:
    def test_sets_confidence(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.7, method="formula")
        assert updated.confidence is not None
        assert updated.confidence.level == 0.7
        assert updated.confidence.method == "formula"

    def test_original_unmodified(self) -> None:
        rel = _rel()
        update_confidence(rel, level=0.3, method="formula")
        assert rel.confidence is None

    def test_preserves_identity(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.3)
        assert updated.relationship_id == rel.relationship_id
        assert updated.source == rel.source
        assert updated.target == rel.target
        assert updated.type == rel.type

    def test_inherits_from_existing(self) -> None:
        conf = RelationshipConfidence(
            level=0.5, method="explicit", evidence_ids=("e1",),
            claim_ids=("c1",), weight=0.7, sources=("s1",),
        )
        rel = _rel(confidence=conf)
        updated = update_confidence(rel, level=0.9)
        assert updated.confidence is not None
        assert updated.confidence.level == 0.9
        assert updated.confidence.method == conf.method
        assert updated.confidence.evidence_ids == ("e1",)
        assert updated.confidence.claim_ids == ("c1",)
        assert updated.confidence.weight == conf.weight
        assert updated.confidence.sources == ("s1",)

    def test_explicit_fields_override(self) -> None:
        rel = _rel()
        updated = update_confidence(
            rel, level=0.5,
            evidence_ids=("e2",), claim_ids=("c2",),
            weight=0.3, sources=("s2",),
        )
        assert updated.confidence is not None
        assert updated.confidence.evidence_ids == ("e2",)
        assert updated.confidence.claim_ids == ("c2",)
        assert updated.confidence.weight == 0.3
        assert updated.confidence.sources == ("s2",)

    def test_metadata_replaces(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.5, metadata={"k": "v"})
        assert updated.confidence is not None
        assert updated.confidence.metadata == {"k": "v"}

    def test_out_of_range_level_rejected(self) -> None:
        rel = _rel()
        with pytest.raises(ValueError):
            update_confidence(rel, level=1.5)

    def test_preserves_provenance(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        rel = _rel(provenance=prov)
        updated = update_confidence(rel, level=0.5)
        assert updated.provenance is prov

    def test_preserves_evidence(self) -> None:
        rel = _rel(evidence_ids=("e1",), weight=0.5)
        updated = update_confidence(rel, level=0.5)
        assert updated.evidence is not None
        assert updated.evidence.evidence_ids == ("e1",)


class TestRoundTrip:
    def test_round_trip(self) -> None:
        rel = _rel(evidence_ids=("e1",), weight=0.8)
        can = canonicalize_relationship(rel)
        from erie.relationships.validation import (
            validate_canonical_relationship,
            validate_relationship,
        )

        assert validate_relationship(rel).valid
        assert validate_canonical_relationship(can).valid

    def test_idempotent_creation(self) -> None:
        a = _rel()
        b = _rel()
        assert a.relationship_id == b.relationship_id

    def test_bidirectional_round_trip(self) -> None:
        rel = create_relationship(
            SRC, TGT, "duplicates",
            direction=RelationshipDirection.BIDIRECTIONAL,
        )
        rev = reverse_relationship(rel)
        assert rev.relationship_id == rel.relationship_id
