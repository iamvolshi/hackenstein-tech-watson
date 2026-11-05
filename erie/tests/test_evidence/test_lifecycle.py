"""Tests for the evidence lifecycle (create/canonicalize/attach/append).

Pure operations: never mutate; always return new immutable objects. The engine
never generates timestamps — acquired_at/occurred_at are caller-supplied
provenance data only.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import pytest

from erie.evidence.exceptions import (
    CanonicalizationError,
    EvidenceValidationError,
)
from erie.evidence.identity import (
    artifact_id,
    canonical_id_from_hash,
    content_fingerprint,
    content_hash,
    source_id,
)
from erie.evidence.lifecycle import (
    append_custody_event,
    attach_provenance,
    canonicalize,
    canonicalize_with_provenance,
    create_artifact,
    create_source,
)
from erie.evidence.models import (
    Artifact,
    EvidenceClass,
    EvidenceSource,
    EvidenceSufficiency,
    IntegrityStatus,
)
from erie.evidence.provenance import EvidenceProvenance
from erie.evidence.validation import validate_artifact

SOURCE_TYPE = "document"
SOURCE_LOC = "file:///reports/q4.pdf"
CONTENT = "Quarterly revenue was one point two million dollars."


@pytest.fixture
def source() -> EvidenceSource:
    return create_source(SOURCE_TYPE, SOURCE_LOC)


@pytest.fixture
def artifact(source: EvidenceSource) -> Artifact:
    return create_artifact(source, CONTENT)


class TestCreateSource:
    def test_deterministic_id(self, source: EvidenceSource) -> None:
        assert source.source_id == source_id(SOURCE_TYPE, SOURCE_LOC)

    def test_id_prefix(self, source: EvidenceSource) -> None:
        assert source.source_id.startswith("source_")

    def test_strips_whitespace(self) -> None:
        s = create_source("  document  ", "  file:///x.pdf  ")
        assert s.type == "document"
        assert s.location == "file:///x.pdf"

    def test_empty_type_rejected(self) -> None:
        with pytest.raises(EvidenceValidationError):
            create_source("", "file:///x.pdf")

    def test_empty_location_rejected(self) -> None:
        with pytest.raises(EvidenceValidationError):
            create_source("document", "")

    def test_metadata_defaults_empty(self, source: EvidenceSource) -> None:
        assert source.metadata == {}

    def test_does_not_use_timestamp_in_id(self, source: EvidenceSource) -> None:
        # Re-creating with different time must yield the same id.
        assert create_source(SOURCE_TYPE, SOURCE_LOC).source_id == source.source_id


class TestCreateArtifact:
    def test_deterministic_id(self, artifact: Artifact) -> None:
        assert artifact.artifact_id == artifact_id(
            artifact.source_id, artifact.fingerprint
        )

    def test_hash_consistent_with_content(self, artifact: Artifact) -> None:
        assert artifact.hash == content_hash(CONTENT)
        assert artifact.fingerprint == content_fingerprint(CONTENT)

    def test_size_recorded(self, artifact: Artifact) -> None:
        assert artifact.hash.size == len(CONTENT.encode("utf-8"))

    def test_empty_content_is_valid(self, source: EvidenceSource) -> None:
        art = create_artifact(source, "")
        assert art.hash.size == 0
        assert art.hash.value == content_hash("").value
        assert validate_artifact(art).valid is True

    def test_none_content_treated_as_empty(self, source: EvidenceSource) -> None:
        assert create_artifact(source, None).hash == content_hash("")

    def test_default_class_is_secondary(self, artifact: Artifact) -> None:
        assert artifact.evidence_class == EvidenceClass.SECONDARY

    def test_custom_class(self, source: EvidenceSource) -> None:
        art = create_artifact(source, "x", evidence_class=EvidenceClass.PRIMARY)
        assert art.evidence_class == EvidenceClass.PRIMARY

    def test_no_provenance_by_default(self, artifact: Artifact) -> None:
        assert artifact.provenance is None

    def test_acquired_at_optional(self, source: EvidenceSource) -> None:
        art = create_artifact(source, "x", acquired_at=datetime(2024, 1, 1, tzinfo=timezone.utc))
        assert art.acquired_at is not None
        # id is independent of acquired_at
        assert create_artifact(source, "x").artifact_id == art.artifact_id


class TestCanonicalize:
    def test_canonical_id_derived_from_hash(self, artifact: Artifact) -> None:
        can = canonicalize(artifact)
        assert can.canonical_id == canonical_id_from_hash(
            artifact.hash.value, artifact.hash.size
        )
        assert can.canonical_id.startswith("canonical_")

    def test_same_content_dedup(self, source: EvidenceSource) -> None:
        a = canonicalize(create_artifact(source, CONTENT))
        b = canonicalize(create_artifact(source, CONTENT))
        assert a.canonical_id == b.canonical_id

    def test_different_content_different_canonical(self, source: EvidenceSource) -> None:
        a = canonicalize(create_artifact(source, "alpha"))
        b = canonicalize(create_artifact(source, "beta"))
        assert a.canonical_id != b.canonical_id

    def test_preserves_hash_and_size(self, artifact: Artifact) -> None:
        can = canonicalize(artifact)
        assert can.hash == artifact.hash
        assert can.size == artifact.hash.size

    def test_invalid_artifact_raises(self) -> None:
        # Construct an artifact with a tampered (invalid) hash directly.
        bad = Artifact(
            artifact_id="artifact_x",
            source_id="source_x",
            content="x",
            hash=content_hash("y"),
            fingerprint=content_fingerprint("x"),
        )
        with pytest.raises(CanonicalizationError):
            canonicalize(bad)

    def test_none_artifact_raises(self) -> None:
        with pytest.raises(CanonicalizationError):
            canonicalize(None)  # type: ignore[arg-type]

    def test_exact_duplicate_of_recorded(self, artifact: Artifact) -> None:
        dup = canonicalize(artifact, is_duplicate_of="canonical_other_id")
        assert dup.exact_duplicate_of == "canonical_other_id"

    def test_invalid_duplicate_of_rejected(self, artifact: Artifact) -> None:
        with pytest.raises(CanonicalizationError):
            canonicalize(artifact, is_duplicate_of="not_canonical")

    def test_self_duplicate_rejected(self, artifact: Artifact) -> None:
        can = canonicalize(artifact)
        with pytest.raises(CanonicalizationError):
            canonicalize(artifact, is_duplicate_of=can.canonical_id)

    def test_revision_group_recorded(self, artifact: Artifact) -> None:
        can = canonicalize(artifact, revision_group_id="group_1")
        assert can.revision_group_id == "group_1"


class TestAttachProvenance:
    def test_attaches_and_preserves_fields(self, artifact: Artifact) -> None:
        prov = EvidenceProvenance(
            origin=SOURCE_LOC, acquisition_method="recovery",
            hash=artifact.hash, integrity=IntegrityStatus.VERIFIED,
        )
        attached = attach_provenance(artifact, prov)
        assert attached.provenance is prov
        assert attached.artifact_id == artifact.artifact_id
        assert attached.hash == artifact.hash
        assert attached.content == artifact.content

    def test_original_unmodified(self, artifact: Artifact) -> None:
        prov = EvidenceProvenance(
            origin=SOURCE_LOC, acquisition_method="recovery",
            hash=artifact.hash,
        )
        attach_provenance(artifact, prov)
        assert artifact.provenance is None

    def test_invalid_provenance_rejected(self, artifact: Artifact) -> None:
        prov = EvidenceProvenance(origin="", acquisition_method="")
        with pytest.raises(EvidenceValidationError):
            attach_provenance(artifact, prov)


class TestCanonicalizeWithProvenance:
    def test_canonical_has_provenance(self, artifact: Artifact) -> None:
        prov = EvidenceProvenance(
            origin=SOURCE_LOC, acquisition_method="recovery",
            hash=artifact.hash, integrity=IntegrityStatus.VERIFIED,
            sufficiency=EvidenceSufficiency.SUFFICIENT,
        )
        can = canonicalize_with_provenance(artifact, prov)
        assert can.provenance is prov
        assert can.provenance.sufficiency == EvidenceSufficiency.SUFFICIENT


class TestAppendCustodyEvent:
    def test_immutable_append(self) -> None:
        prov = EvidenceProvenance(origin="x", acquisition_method="api")
        extended = append_custody_event(prov, stage="verified", actor="Lestrade")
        assert len(prov.chain_of_custody) == 0
        assert len(extended.chain_of_custody) == 1
        assert extended.chain_of_custody[0].stage == "verified"

    def test_optional_occurred_at(self) -> None:
        prov = EvidenceProvenance(origin="x", acquisition_method="api")
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)
        extended = append_custody_event(
            prov, stage="verified", actor="Lestrade", occurred_at=now,
        )
        assert extended.chain_of_custody[0].occurred_at == now

    def test_empty_stage_rejected(self) -> None:
        prov = EvidenceProvenance(origin="x", acquisition_method="api")
        with pytest.raises(EvidenceValidationError):
            append_custody_event(prov, stage="  ", actor="a")

    def test_custody_entry_str(self) -> None:
        prov = EvidenceProvenance(origin="x", acquisition_method="api")
        entry = append_custody_event(prov, stage="verified", actor="Lestrade")
        assert entry.chain_of_custody[0].actor == "Lestrade"

    def test_origin_preserved(self) -> None:
        prov = EvidenceProvenance(
            origin="orig", acquisition_method="api",
            transformation_lineage=("t1",), canonical_lineage=("c1",),
        )
        extended = append_custody_event(prov, stage="x", actor="a")
        assert extended.origin == "orig"
        assert extended.transformation_lineage == ("t1",)
        assert extended.canonical_lineage == ("c1",)


class TestRoundTrip:
    def test_create_validate_canonicalize_round_trip(self, source: EvidenceSource) -> None:
        art = create_artifact(source, CONTENT)
        can = canonicalize(art)
        from erie.evidence.validation import validate_artifact, validate_canonical
        assert validate_artifact(art).valid is True
        assert validate_canonical(can).valid is True
        assert canonicalize(art).canonical_id == can.canonical_id

    def test_idempotent_canonicalization(self, artifact: Artifact) -> None:
        first = canonicalize(artifact)
        second = canonicalize(artifact)
        assert first == second


def test_create_artifact_rejects_invalid_source(source: EvidenceSource) -> None:
    malformed = replace(source, source_id="source_forged")

    with pytest.raises(EvidenceValidationError, match="source is invalid"):
        create_artifact(malformed, CONTENT)


def test_attach_provenance_rejects_invalid_artifact(artifact: Artifact) -> None:
    malformed = replace(artifact, hash=content_hash("different"))
    provenance = EvidenceProvenance(
        origin=SOURCE_LOC,
        acquisition_method="api",
    )

    with pytest.raises(EvidenceValidationError, match="invalid artifact"):
        attach_provenance(malformed, provenance)


def test_append_custody_rejects_invalid_provenance() -> None:
    malformed = EvidenceProvenance(origin="", acquisition_method="api")

    with pytest.raises(EvidenceValidationError, match="invalid provenance"):
        append_custody_event(malformed, "ingested", "test")


def test_create_source_rejects_non_string_descriptor() -> None:
    with pytest.raises(EvidenceValidationError, match="Source type"):
        create_source(123, "file:///source")  # type: ignore[arg-type]

    with pytest.raises(EvidenceValidationError, match="Source location"):
        create_source("document", 123)  # type: ignore[arg-type]
