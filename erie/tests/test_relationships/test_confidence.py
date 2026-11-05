"""Tests for relationship confidence semantics.

RelationshipConfidence is a structured, explainable confidence model that
captures the level, derivation method, and inputs so relationships remain
explainable (OCME-010 §Provenance / §Validation confidence bounds).
"""

from __future__ import annotations

import pytest

from erie.relationships.lifecycle import (
    create_relationship,
    update_confidence,
)
from erie.relationships.models import (
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipProvenance,
)

SRC = EndpointRef("entity", "e1")
TGT = EndpointRef("claim", "c1")


def _rel(**kw: object) -> Relationship:
    defaults: dict[str, object] = dict(
        source=SRC, target=TGT, rel_type="supports",
    )
    defaults.update(kw)
    return create_relationship(**defaults)  # type: ignore[arg-type]


class TestRelationshipConfidenceModel:
    def test_defaults(self) -> None:
        conf = RelationshipConfidence()
        assert conf.level == 1.0
        assert conf.method == "explicit"
        assert conf.evidence_ids == ()
        assert conf.claim_ids == ()
        assert conf.weight == 1.0
        assert conf.sources == ()

    def test_full_construction(self) -> None:
        conf = RelationshipConfidence(
            level=0.75,
            method="formula",
            evidence_ids=("e1", "e2"),
            claim_ids=("c1",),
            weight=0.6,
            sources=("s1", "s2"),
            metadata={"note": "test"},
        )
        assert conf.level == 0.75
        assert conf.method == "formula"
        assert conf.evidence_ids == ("e1", "e2")
        assert conf.claim_ids == ("c1",)
        assert conf.weight == 0.6
        assert conf.sources == ("s1", "s2")

    def test_level_zero(self) -> None:
        conf = RelationshipConfidence(level=0.0)
        assert conf.level == 0.0

    def test_level_one(self) -> None:
        conf = RelationshipConfidence(level=1.0)
        assert conf.level == 1.0

    def test_level_above_one_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            RelationshipConfidence(level=1.01)

    def test_level_below_zero_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            RelationshipConfidence(level=-0.01)

    def test_weight_above_one_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            RelationshipConfidence(level=0.5, weight=1.01)

    def test_weight_below_zero_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            RelationshipConfidence(level=0.5, weight=-0.01)

    def test_frozen(self) -> None:
        conf = RelationshipConfidence(level=0.5)
        with pytest.raises(Exception):
            conf.level = 0.9  # type: ignore[misc]


class TestUpdateConfidence:
    def test_sets_level(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.6, method="formula")
        assert updated.confidence is not None
        assert updated.confidence.level == 0.6
        assert updated.confidence.method == "formula"

    def test_sets_level_zero(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.0)
        assert updated.confidence is not None
        assert updated.confidence.level == 0.0

    def test_sets_level_one(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=1.0)
        assert updated.confidence is not None
        assert updated.confidence.level == 1.0

    def test_level_above_one_rejected(self) -> None:
        rel = _rel()
        with pytest.raises(ValueError):
            update_confidence(rel, level=2.0)

    def test_level_below_zero_rejected(self) -> None:
        rel = _rel()
        with pytest.raises(ValueError):
            update_confidence(rel, level=-0.5)

    def test_inherits_from_existing_confidence(self) -> None:
        old = RelationshipConfidence(
            level=0.5, method="explicit", evidence_ids=("e1",),
            claim_ids=("c1",), weight=0.8, sources=("s1",),
        )
        rel = _rel(confidence=old)
        updated = update_confidence(rel, level=0.9)
        assert updated.confidence is not None
        assert updated.confidence.method == old.method
        assert updated.confidence.evidence_ids == ("e1",)
        assert updated.confidence.claim_ids == ("c1",)
        assert updated.confidence.weight == old.weight
        assert updated.confidence.sources == ("s1",)

    def test_explicit_evidence_ids_override(self) -> None:
        old = RelationshipConfidence(level=0.5, evidence_ids=("e1",))
        rel = _rel(confidence=old)
        updated = update_confidence(rel, level=0.9, evidence_ids=("e2", "e3"))
        assert updated.confidence is not None
        assert updated.confidence.evidence_ids == ("e2", "e3")

    def test_weight_override(self) -> None:
        old = RelationshipConfidence(level=0.5, weight=0.3)
        rel = _rel(confidence=old)
        updated = update_confidence(rel, level=0.4, weight=0.9)
        assert updated.confidence is not None
        assert updated.confidence.weight == 0.9

    def test_sources_override(self) -> None:
        old = RelationshipConfidence(level=0.5, sources=("s1",))
        rel = _rel(confidence=old)
        updated = update_confidence(rel, level=0.4, sources=("s2", "s3"))
        assert updated.confidence is not None
        assert updated.confidence.sources == ("s2", "s3")

    def test_metadata_override(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.5, metadata={"k": "v"})
        assert updated.confidence is not None
        assert updated.confidence.metadata == {"k": "v"}

    def test_no_existing_confidence_uses_defaults(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.5, method="formula")
        assert updated.confidence is not None
        assert updated.confidence.evidence_ids == ()
        assert updated.confidence.claim_ids == ()
        assert updated.confidence.weight == 1.0

    def test_validation_runs(self) -> None:
        """update_confidence passes validation; out-of-range is caught by model."""
        rel = _rel()
        updated = update_confidence(rel, level=0.5)
        assert updated.confidence is not None

    def test_original_unmodified(self) -> None:
        rel = _rel()
        update_confidence(rel, level=0.3)
        assert rel.confidence is None

    def test_preserves_identity_fields(self) -> None:
        rel = _rel()
        updated = update_confidence(rel, level=0.3)
        assert updated.relationship_id == rel.relationship_id
        assert updated.source == rel.source
        assert updated.target == rel.target
        assert updated.type == rel.type
        assert updated.direction == rel.direction

    def test_preserves_provenance(self) -> None:
        prov = RelationshipProvenance(origin="o", creator="c")
        rel = _rel(provenance=prov)
        updated = update_confidence(rel, level=0.3)
        assert updated.provenance is prov


class TestConfidenceWithBidirectional:
    def test_confidence_survives_reverse(self) -> None:
        from erie.relationships.lifecycle import reverse_relationship

        conf = RelationshipConfidence(level=0.8, method="formula")
        rel = create_relationship(
            SRC, TGT, "duplicates",
            direction=RelationshipDirection.BIDIRECTIONAL,
            allow_self_loop=True,
            confidence=conf,
        )
        rev = reverse_relationship(rel)
        assert rev.confidence is conf
