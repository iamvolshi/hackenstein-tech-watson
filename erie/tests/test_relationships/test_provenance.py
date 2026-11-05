"""Tests for relationship provenance and confidence provenance semantics.

Covers originating evidence, originating claims, derivation source, confidence
inputs, and supporting references.
"""

from __future__ import annotations

from erie.relationships.lifecycle import (
    attach_provenance,
    canonicalize_relationship,
    create_relationship,
    update_confidence,
)
from erie.relationships.models import (
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipProvenance,
    RelationshipStrength,
)
from erie.relationships.validation import validate_relationship_provenance

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


def _rel(**kw: object) -> Relationship:
    defaults: dict[str, object] = dict(
        source=SRC, target=TGT, rel_type="supports",
        direction=RelationshipDirection.FORWARD,
        strength=RelationshipStrength.ASSERTIVE,
    )
    defaults.update(kw)
    return create_relationship(**defaults)  # type: ignore[arg-type]


class TestOriginatingEvidence:
    def test_evidence_ids_carried(self) -> None:
        rel = _rel(evidence_ids=("ev_1", "ev_2"))
        assert rel.evidence is not None
        assert rel.evidence.evidence_ids == ("ev_1", "ev_2")

    def test_empty_evidence_ids_default(self) -> None:
        rel = _rel()
        assert rel.evidence is not None
        assert rel.evidence.evidence_ids == ()


class TestOriginatingClaims:
    def test_claim_ids_carried(self) -> None:
        rel = _rel(claim_ids=("claim_a", "claim_b"))
        assert rel.evidence is not None
        assert rel.evidence.claim_ids == ("claim_a", "claim_b")

    def test_evidence_and_claims_together(self) -> None:
        rel = _rel(
            evidence_ids=("ev_1",),
            claim_ids=("claim_a",),
        )
        assert rel.evidence is not None
        assert rel.evidence.evidence_ids == ("ev_1",)
        assert rel.evidence.claim_ids == ("claim_a",)


class TestConfidenceInputs:
    def test_weight_in_evidence(self) -> None:
        rel = _rel(evidence_ids=("ev_1",), weight=0.75)
        assert rel.evidence is not None
        assert rel.evidence.weight == 0.75

    def test_confidence_model_level(self) -> None:
        conf = RelationshipConfidence(
            level=0.85, method="evidence_weighted",
            evidence_ids=("ev_1",), weight=0.9,
        )
        rel = _rel(confidence=conf)
        assert rel.confidence is not None
        assert rel.confidence.level == 0.85
        assert rel.confidence.method == "evidence_weighted"
        assert rel.confidence.evidence_ids == ("ev_1",)

    def test_provenance_confidence(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c", confidence=0.6, confidence_method="formula",
        )
        rel = _rel(provenance=prov)
        assert rel.provenance is not None
        assert rel.provenance.confidence == 0.6
        assert rel.provenance.confidence_method == "formula"


class TestSupportingReferences:
    def test_supporting_references_on_provenance(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c",
            supporting_references=("ref://a", "ref://b"),
        )
        assert prov.supporting_references == ("ref://a", "ref://b")

    def test_supporting_references_default_empty(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        assert prov.supporting_references == ()


class TestDerivationSource:
    def test_derivation_chain(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c",
            derivation_chain=("rel_a", "rel_b"),
        )
        assert prov.derivation_chain == ("rel_a", "rel_b")

    def test_derivation_chain_invalidates_empty_entry(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c", derivation_chain=("rel_a", ""),
        )
        result = validate_relationship_provenance(prov)
        assert not result.valid

    def test_canonical_preserves_derivation_chain(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c",
            derivation_chain=("rel_a",),
            supporting_references=("ref://x",),
        )
        rel = _rel(provenance=prov)
        can = canonicalize_relationship(rel)
        assert can.provenance is prov
        assert can.provenance.derivation_chain == ("rel_a",)
        assert can.provenance.supporting_references == ("ref://x",)

    def test_attach_provenance_preserves_references(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c",
            supporting_references=("ref://y",),
        )
        rel = _rel()
        attached = attach_provenance(rel, prov)
        assert attached.provenance is prov
        assert attached.provenance.supporting_references == ("ref://y",)


class TestUpdateConfidencePreservesProvenance:
    def test_confidence_update_does_not_lose_provenance(self) -> None:
        prov = RelationshipProvenance(
            origin="o", creator="c",
            supporting_references=("ref://z",),
        )
        rel = _rel(provenance=prov)
        updated = update_confidence(rel, level=0.4, method="formula")
        assert updated.provenance is prov
        assert updated.confidence is not None
        assert updated.confidence.level == 0.4

    def test_confidence_and_provenance_together(self) -> None:
        conf = RelationshipConfidence(level=0.9, method="evidence_weighted")
        prov = RelationshipProvenance(
            origin="src", creator="Wiggins",
            supporting_references=("ref://a",),
            derivation_chain=("rel_1",),
            confidence=0.8, confidence_method="formula",
        )
        rel = _rel(confidence=conf, provenance=prov)
        updated = update_confidence(rel, level=0.6)
        assert updated.provenance is prov
        assert updated.provenance.supporting_references == ("ref://a",)
        assert updated.confidence is not None
        assert updated.confidence.level == 0.6
