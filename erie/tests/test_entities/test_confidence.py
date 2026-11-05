"""Tests for EntityConfidence model and update_confidence lifecycle.

Covers construction bounds, immutability, inheritance, and the
update_confidence pure-function lifecycle.
"""

from __future__ import annotations

import pytest

from erie.entities.lifecycle import create_entity, update_confidence
from erie.entities.models import (
    Entity,
    EntityConfidence,
    EntityType,
)
from erie.entities.validation import validate_entity


def _entity(
    confidence: EntityConfidence | None = None,
) -> Entity:
    return create_entity(
        "Alice", EntityType.PERSON, confidence=confidence,
    )


class TestEntityConfidenceModel:
    def test_defaults(self) -> None:
        conf = EntityConfidence()
        assert conf.level == 1.0
        assert conf.method == "explicit"
        assert conf.evidence_ids == ()
        assert conf.claim_ids == ()
        assert conf.weight == 1.0
        assert conf.sources == ()
        assert conf.metadata == {}

    def test_immutable(self) -> None:
        conf = EntityConfidence(level=0.8, method="formula")
        with pytest.raises(Exception):
            conf.level = 0.9  # type: ignore[misc]

    def test_level_one_valid(self) -> None:
        conf = EntityConfidence(level=1.0)
        assert conf.level == 1.0

    def test_level_zero_valid(self) -> None:
        conf = EntityConfidence(level=0.0)
        assert conf.level == 0.0

    def test_level_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            EntityConfidence(level=1.5)

    def test_level_negative_rejected(self) -> None:
        with pytest.raises(ValueError, match="level"):
            EntityConfidence(level=-0.1)

    def test_weight_out_of_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            EntityConfidence(level=0.5, weight=1.5)

    def test_weight_negative_rejected(self) -> None:
        with pytest.raises(ValueError, match="weight"):
            EntityConfidence(level=0.5, weight=-0.1)

    def test_weight_zero_valid(self) -> None:
        conf = EntityConfidence(level=0.5, weight=0.0)
        assert conf.weight == 0.0

    def test_custom_method(self) -> None:
        conf = EntityConfidence(level=0.8, method="evidence_weighted")
        assert conf.method == "evidence_weighted"

    def test_custom_evidence_ids(self) -> None:
        conf = EntityConfidence(level=0.8, evidence_ids=("e1", "e2"))
        assert conf.evidence_ids == ("e1", "e2")

    def test_custom_claim_ids(self) -> None:
        conf = EntityConfidence(level=0.8, claim_ids=("c1", "c2"))
        assert conf.claim_ids == ("c1", "c2")

    def test_custom_sources(self) -> None:
        conf = EntityConfidence(level=0.8, sources=("src1",))
        assert conf.sources == ("src1",)

    def test_custom_metadata(self) -> None:
        conf = EntityConfidence(level=0.8, metadata={"key": "val"})
        assert conf.metadata == {"key": "val"}

    def test_str_idempotent(self) -> None:
        conf = EntityConfidence(level=0.8)
        assert conf.level == 0.8


class TestUpdateConfidence:
    def test_updates_level(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=0.75)
        assert result.confidence is not None
        assert result.confidence.level == 0.75

    def test_updates_method(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=0.8, method="formula")
        assert result.confidence is not None
        assert result.confidence.method == "formula"

    def test_immutability_original_unchanged(self) -> None:
        entity = _entity(confidence=EntityConfidence(level=0.5))
        update_confidence(entity, level=0.9)
        assert entity.confidence is not None
        assert entity.confidence.level == 0.5

    def test_inherits_evidence_ids(self) -> None:
        conf = EntityConfidence(
            level=0.5, evidence_ids=("e1", "e2"), method="formula"
        )
        entity = _entity(confidence=conf)
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.evidence_ids == ("e1", "e2")

    def test_inherits_claim_ids(self) -> None:
        conf = EntityConfidence(
            level=0.5, claim_ids=("c1",), method="formula"
        )
        entity = _entity(confidence=conf)
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.claim_ids == ("c1",)

    def test_inherits_weight(self) -> None:
        conf = EntityConfidence(level=0.5, weight=0.8, method="formula")
        entity = _entity(confidence=conf)
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.weight == 0.8

    def test_inherits_sources(self) -> None:
        conf = EntityConfidence(
            level=0.5, sources=("src1",), method="formula"
        )
        entity = _entity(confidence=conf)
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.sources == ("src1",)

    def test_inherits_metadata(self) -> None:
        conf = EntityConfidence(
            level=0.5, metadata={"key": "val"}, method="formula"
        )
        entity = _entity(confidence=conf)
        result = update_confidence(entity, level=0.9)
        assert result.confidence is not None
        assert result.confidence.metadata == {"key": "val"}

    def test_overrides_evidence_ids(self) -> None:
        entity = _entity()
        result = update_confidence(
            entity, level=0.9, evidence_ids=("new_e1",)
        )
        assert result.confidence is not None
        assert result.confidence.evidence_ids == ("new_e1",)

    def test_overrides_claim_ids(self) -> None:
        entity = _entity()
        result = update_confidence(
            entity, level=0.9, claim_ids=("new_c1",)
        )
        assert result.confidence is not None
        assert result.confidence.claim_ids == ("new_c1",)

    def test_overrides_weight(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=0.9, weight=0.7)
        assert result.confidence is not None
        assert result.confidence.weight == 0.7

    def test_overrides_sources(self) -> None:
        entity = _entity()
        result = update_confidence(
            entity, level=0.9, sources=("new_src",)
        )
        assert result.confidence is not None
        assert result.confidence.sources == ("new_src",)

    def test_overrides_metadata(self) -> None:
        entity = _entity()
        result = update_confidence(
            entity, level=0.9, metadata={"new_key": "new_val"}
        )
        assert result.confidence is not None
        assert result.confidence.metadata == {"new_key": "new_val"}

    def test_no_existing_confidence_uses_defaults(self) -> None:
        entity = _entity(confidence=None)
        result = update_confidence(entity, level=0.8, method="formula")
        assert result.confidence is not None
        assert result.confidence.level == 0.8
        assert result.confidence.evidence_ids == ()
        assert result.confidence.weight == 1.0

    def test_level_above_one_rejected(self) -> None:
        entity = _entity()
        with pytest.raises(ValueError):
            update_confidence(entity, level=1.5)

    def test_level_below_zero_rejected(self) -> None:
        entity = _entity()
        with pytest.raises(ValueError):
            update_confidence(entity, level=-0.1)

    def test_weight_above_one_rejected(self) -> None:
        entity = _entity()
        with pytest.raises(ValueError):
            update_confidence(entity, level=0.8, weight=1.5)

    def test_weight_below_zero_rejected(self) -> None:
        entity = _entity()
        with pytest.raises(ValueError):
            update_confidence(entity, level=0.8, weight=-0.1)

    def test_validates_after_update(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=0.8, method="formula")
        assert validate_entity(result).valid is True

    def test_bidirectional_level_zero(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=0.0)
        assert result.confidence is not None
        assert result.confidence.level == 0.0

    def test_bidirectional_level_one(self) -> None:
        entity = _entity()
        result = update_confidence(entity, level=1.0)
        assert result.confidence is not None
        assert result.confidence.level == 1.0
