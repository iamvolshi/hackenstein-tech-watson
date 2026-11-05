"""Tests for investigation lifecycle operations — immutable, pure, validated."""

from __future__ import annotations

import pytest

from erie.investigation.exceptions import (
    InvestigationCompositionError,
    InvestigationIdentityError,
    InvestigationValidationError,
)
from erie.investigation.identity import (
    canonical_investigation_id,
    investigation_identity,
)
from erie.investigation.lifecycle import (
    attach_canon,
    attach_claim,
    attach_entity,
    attach_evidence,
    attach_reference,
    attach_relationship,
    canonicalize_investigation,
    create_identity,
    create_investigation,
    recalculate_statistics,
    update_summary,
    validate,
)
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationReference,
    InvestigationStatus,
    ReferenceKind,
)
from erie.investigation.validation import validate_investigation_identity


class TestCreateInvestigation:
    def test_basic(self) -> None:
        inv = create_investigation("investigation-001")
        assert inv.investigation_id == "investigation-001"
        assert inv.canonical_id == canonical_investigation_id("investigation-001")
        assert inv.references == ()
        assert inv.statistics.total_references == 0

    def test_normalizes_id(self) -> None:
        inv = create_investigation("  Investigation 001  ")
        assert inv.investigation_id == "investigation 001"

    def test_rejects_empty(self) -> None:
        with pytest.raises(InvestigationValidationError, match="required"):
            create_investigation("")

    def test_deterministic(self) -> None:
        a = create_investigation("my-inv")
        b = create_investigation("my-inv")
        assert a.investigation_id == b.investigation_id
        assert a.canonical_id == b.canonical_id

    def test_returns_new_instance(self) -> None:
        inv = create_investigation("inv-1")
        assert isinstance(inv, Investigation)


class TestCreateIdentity:
    def test_returns_pair(self) -> None:
        iid, cid = create_identity("investigation-001")
        assert iid == "investigation-001"
        assert cid == canonical_investigation_id("investigation-001")

    def test_rejects_empty(self) -> None:
        with pytest.raises(InvestigationIdentityError, match="required"):
            create_identity("")


class TestAttachReference:
    def test_attaches_new(self) -> None:
        inv = create_investigation("inv-1")
        ref = InvestigationReference(reference_id="ev-1", kind=ReferenceKind.EVIDENCE)
        result = attach_reference(inv, ref)
        assert len(result.references) == 1
        assert result.statistics.evidence_count == 1
        assert result.statistics.total_references == 1

    def test_immutable_original(self) -> None:
        inv = create_investigation("inv-1")
        ref = InvestigationReference(reference_id="ev-1", kind=ReferenceKind.EVIDENCE)
        attach_reference(inv, ref)
        assert inv.references == ()  # original unchanged

    def test_dedup_replace(self) -> None:
        inv = create_investigation("inv-1")
        ref1 = InvestigationReference(reference_id="ev-1", kind=ReferenceKind.EVIDENCE)
        ref2 = InvestigationReference(
            reference_id="ev-1",
            kind=ReferenceKind.EVIDENCE,
            description="updated",
        )
        inv = attach_reference(inv, ref1)
        inv = attach_reference(inv, ref2)
        assert len(inv.references) == 1
        assert inv.references[0].description == "updated"

    def test_rejects_invalid_ref(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            InvestigationReference(reference_id="", kind=ReferenceKind.EVIDENCE)


class TestAttachEvidence:
    def test(self) -> None:
        inv = create_investigation("inv-1")
        result = attach_evidence(inv, "ev-1", description="a document")
        assert len(result.references) == 1
        assert result.references[0].kind == ReferenceKind.EVIDENCE
        assert result.references[0].reference_id == "ev-1"
        assert result.statistics.evidence_count == 1


class TestAttachClaim:
    def test(self) -> None:
        inv = create_investigation("inv-1")
        result = attach_claim(inv, "claim-1")
        assert result.references[0].kind == ReferenceKind.CLAIM
        assert result.statistics.claim_count == 1


class TestAttachEntity:
    def test(self) -> None:
        inv = create_investigation("inv-1")
        result = attach_entity(inv, "ent-1")
        assert result.references[0].kind == ReferenceKind.ENTITY
        assert result.statistics.entity_count == 1


class TestAttachRelationship:
    def test(self) -> None:
        inv = create_investigation("inv-1")
        result = attach_relationship(inv, "rel-1")
        assert result.references[0].kind == ReferenceKind.RELATIONSHIP
        assert result.statistics.relationship_count == 1


class TestAttachCanon:
    def test(self) -> None:
        inv = create_investigation("inv-1")
        result = attach_canon(inv, "event_abc123")
        assert result.references[0].kind == ReferenceKind.CANON
        assert result.statistics.canon_event_count == 1


class TestUpdateSummary:
    def test_title(self) -> None:
        inv = create_investigation("inv-1")
        result = update_summary(inv, title="My Investigation")
        assert result.summary.title == "My Investigation"

    def test_status_str(self) -> None:
        inv = create_investigation("inv-1")
        result = update_summary(inv, status="building")
        assert result.summary.status == InvestigationStatus.BUILDING

    def test_status_enum(self) -> None:
        inv = create_investigation("inv-1")
        result = update_summary(inv, status=InvestigationStatus.COMPLETE)
        assert result.summary.status == InvestigationStatus.COMPLETE

    def test_invalid_status_string(self) -> None:
        inv = create_investigation("inv-1")
        with pytest.raises(InvestigationValidationError, match="status"):
            update_summary(inv, status="bogus")

    def test_immutable(self) -> None:
        inv = create_investigation("inv-1")
        result = update_summary(inv, title="x")
        assert inv.summary.title == ""
        assert inv.summary != result.summary


class TestRecalculateStatistics:
    def test_recomputes(self) -> None:
        inv = create_investigation("inv-1")
        inv = attach_evidence(inv, "ev-1")
        inv = attach_claim(inv, "c-1")
        inv = attach_claim(inv, "c-2")
        inv = attach_evidence(inv, "ev-1", description="replace")  # dedup
        assert inv.statistics.evidence_count == 1
        assert inv.statistics.claim_count == 2
        assert inv.statistics.total_references == 3

    def test_recalculate_after_manual_change(self) -> None:
        inv = create_investigation("inv-1")
        inv = attach_evidence(inv, "e1")
        inv = recalculate_statistics(inv)
        assert inv.statistics.evidence_count == 1


class TestCanonicalizeInvestigation:
    def test_basic(self) -> None:
        inv = create_investigation("inv-1")
        canonical = canonicalize_investigation(inv)
        assert canonical.canonical_id == inv.canonical_id
        assert canonical.investigation_id == inv.investigation_id
        assert isinstance(canonical, CanonicalInvestigation)

    def test_rejects_none(self) -> None:
        with pytest.raises(InvestigationCompositionError):
            canonicalize_investigation(None)  # type: ignore[arg-type]

    def test_rejects_self_duplicate(self) -> None:
        inv = create_investigation("inv-1")
        with pytest.raises(InvestigationCompositionError, match="self"):
            canonicalize_investigation(inv, is_duplicate_of=inv.canonical_id)

    def test_rejects_invalid_duplicate_id(self) -> None:
        inv = create_investigation("inv-1")
        with pytest.raises(InvestigationCompositionError, match="investigation_"):
            canonicalize_investigation(inv, is_duplicate_of="entity_abc")

    def test_passes_revisions(self) -> None:
        inv = create_investigation("inv-1")
        canonical = canonicalize_investigation(inv, revision_group_id="rev-group-1")
        assert canonical.revision_group_id == "rev-group-1"


class TestSchemaVersionForwarding:
    def test_create_validate_with_schema_version_2(self) -> None:
        inv_v2 = create_investigation("inv-v2", schema_version=2)
        inv_v1 = create_investigation("inv-v2")
        assert inv_v2.schema_version == 2
        assert inv_v2.canonical_id != inv_v1.canonical_id
        assert validate(inv_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        identity = investigation_identity("inv-v2", schema_version=2)
        assert identity.schema_version == 2
        assert validate_investigation_identity(identity).valid

    def test_canonicalize_with_schema_version_2(self) -> None:
        inv = create_investigation("inv-v2", schema_version=2)
        canonical = canonicalize_investigation(inv, revision_group_id="rg-2")
        assert canonical.schema_version == 2
        assert canonical.canonical_id == inv.canonical_id
        assert validate(canonical).valid


class TestValidate:
    def test_investigation(self) -> None:
        inv = create_investigation("inv-1")
        result = validate(inv)
        assert result.valid

    def test_canonical_investigation(self) -> None:
        inv = create_investigation("inv-1")
        canonical = canonicalize_investigation(inv)
        result = validate(canonical)
        assert result.valid

    def test_none(self) -> None:
        result = validate(None)
        assert not result.valid
