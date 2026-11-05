"""Tests for evidence-domain validation (engine invariants only)."""

from __future__ import annotations

from dataclasses import replace

from erie.evidence.lifecycle import (
    attach_provenance,
    canonicalize,
    create_artifact,
    create_source,
)
from erie.evidence.models import (
    Artifact,
    CanonicalArtifact,
    EvidenceFingerprint,
    EvidenceHash,
    EvidenceSource,
    IntegrityStatus,
)
from erie.evidence.provenance import ChainEntry, EvidenceProvenance
from erie.evidence.validation import (
    validate_artifact,
    validate_canonical,
    validate_evidence,
    validate_evidence_provenance,
    validate_source,
)


def _source() -> EvidenceSource:
    return create_source("document", "file:///reports/q4.pdf")


def _artifact(content: str = "body content") -> Artifact:
    return create_artifact(_source(), content)


class TestValidateSource:
    def test_valid_source(self) -> None:
        result = validate_source(_source())
        assert result.valid is True
        assert result.issues == ()

    def test_none_is_invalid(self) -> None:
        result = validate_source(None)
        assert result.valid is False
        assert any(i.code == "missing_source" for i in result.issues)

    def test_invalid_prefix(self) -> None:
        s = EvidenceSource(source_id="artifact_broken", type="document", location="file:///x.pdf")
        result = validate_source(s)
        assert result.valid is False
        assert any(i.code == "invalid_source_id" for i in result.issues)

    def test_mismatched_id(self) -> None:
        s = EvidenceSource(source_id="source_wrong", type="document", location="file:///x.pdf")
        result = validate_source(s)
        assert result.valid is False
        assert any(i.code == "source_id_mismatch" for i in result.issues)

    def test_empty_descriptor(self) -> None:
        s = EvidenceSource(source_id="source_abc", type="", location="")
        result = validate_source(s)
        assert result.valid is False
        assert any(i.code == "missing_source_descriptor" for i in result.issues)


class TestValidateArtifact:
    def test_valid_artifact(self) -> None:
        result = validate_artifact(_artifact())
        assert result.valid is True

    def test_none_invalid(self) -> None:
        result = validate_artifact(None)
        assert not result.valid

    def test_hash_tamper_detected(self) -> None:
        art = _artifact("body")
        tampered = Artifact(
            artifact_id=art.artifact_id,
            source_id=art.source_id,
            content=art.content,
            hash=EvidenceHash(algorithm="sha256", value="0" * 64, size=art.hash.size),
            fingerprint=art.fingerprint,
            evidence_class=art.evidence_class,
        )
        result = validate_artifact(tampered)
        assert not result.valid
        assert any(i.code == "hash_mismatch" for i in result.issues)

    def test_fingerprint_tamper_detected(self) -> None:
        art = _artifact("body")
        tampered = Artifact(
            artifact_id=art.artifact_id,
            source_id=art.source_id,
            content=art.content,
            hash=art.hash,
            fingerprint=EvidenceFingerprint(value="deadbeefdeadbeef"),
            evidence_class=art.evidence_class,
        )
        result = validate_artifact(tampered)
        assert not result.valid
        assert any(i.code == "fingerprint_mismatch" for i in result.issues)

    def test_id_mismatch(self) -> None:
        art = _artifact("body")
        bad = Artifact(
            artifact_id="artifact_wrong",
            source_id=art.source_id,
            content=art.content,
            hash=art.hash,
            fingerprint=art.fingerprint,
            evidence_class=art.evidence_class,
        )
        result = validate_artifact(bad)
        assert not result.valid
        assert any(i.code == "artifact_id_mismatch" for i in result.issues)

    def test_missing_source_id_invalid_not_raise(self) -> None:
        # A malformed artifact with no source_id must return an invalid result,
        # not crash the validator with an uncaught ValueError.
        art = _artifact("body")
        bad = Artifact(
            artifact_id=art.artifact_id,
            source_id="",
            content=art.content,
            hash=art.hash,
            fingerprint=art.fingerprint,
            evidence_class=art.evidence_class,
        )
        result = validate_artifact(bad)
        assert not result.valid
        assert any(i.code == "missing_source_id" for i in result.issues)


class TestValidateCanonical:
    def test_valid_canonical(self) -> None:
        from erie.evidence.lifecycle import canonicalize
        result = validate_canonical(canonicalize(_artifact()))
        assert result.valid is True

    def test_none_invalid(self) -> None:
        result = validate_canonical(None)
        assert not result.valid

    def test_id_mismatch(self) -> None:
        can = canonicalize(_artifact())
        bad = CanonicalArtifact(
            canonical_id="canonical_broken",
            artifact_id=can.artifact_id,
            hash=can.hash,
            size=can.size,
        )
        result = validate_canonical(bad)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)

    def test_self_duplicate_invalid(self) -> None:
        from erie.evidence.lifecycle import canonicalize
        can = canonicalize(_artifact())
        bad = CanonicalArtifact(
            canonical_id=can.canonical_id,
            artifact_id=can.artifact_id,
            hash=can.hash,
            size=can.size,
            exact_duplicate_of=can.canonical_id,
        )
        result = validate_canonical(bad)
        assert any(i.code == "self_duplicate" for i in result.issues)

    def test_size_mismatch_invalid(self) -> None:
        from erie.evidence.identity import canonical_id_from_hash
        from erie.evidence.lifecycle import canonicalize
        can = canonicalize(_artifact())
        # A size that contradicts hash.size must be rejected: canonical_id is
        # derived from hash.value + size, so an inconsistent size silently
        # changes identity.
        bad = CanonicalArtifact(
            canonical_id=canonical_id_from_hash(can.hash.value, 999),
            artifact_id=can.artifact_id,
            hash=can.hash,
            size=999,
        )
        result = validate_canonical(bad)
        assert not result.valid
        assert any(i.code == "size_mismatch" for i in result.issues)


class TestValidateProvenance:
    def test_none_is_valid(self) -> None:
        assert validate_evidence_provenance(None).valid is True

    def test_missing_origin(self) -> None:
        prov = EvidenceProvenance(origin="", acquisition_method="api")
        result = validate_evidence_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)

    def test_missing_acquisition_method(self) -> None:
        prov = EvidenceProvenance(origin="x", acquisition_method="")
        result = validate_evidence_provenance(prov)
        assert any(i.code == "missing_acquisition_method" for i in result.issues)

    def test_verified_without_hash(self) -> None:
        prov = EvidenceProvenance(
            origin="x", acquisition_method="api", integrity=IntegrityStatus.VERIFIED
        )
        result = validate_evidence_provenance(prov)
        assert any(i.code == "unverified_integrity" for i in result.issues)

    def test_empty_custody_entry(self) -> None:
        prov = EvidenceProvenance(
            origin="x", acquisition_method="api",
            chain_of_custody=(ChainEntry(stage="", actor="a"),),
        )
        result = validate_evidence_provenance(prov)
        assert any(i.code == "empty_custody_stage" for i in result.issues)


class TestValidateEvidenceEndToEnd:
    def test_artifact_with_valid_provenance(self) -> None:
        art = _artifact()
        prov = EvidenceProvenance(
            origin="file:///x", acquisition_method="recovery",
            hash=art.hash, integrity=IntegrityStatus.VERIFIED,
        )
        attached = attach_provenance(art, prov)
        result = validate_evidence(attached)
        assert result.valid is True


def test_canonical_missing_hash_returns_invalid_result() -> None:
    canonical = canonicalize(_artifact())
    malformed = CanonicalArtifact(
        canonical_id=canonical.canonical_id,
        artifact_id=canonical.artifact_id,
        hash=None,  # type: ignore[arg-type]
        size=canonical.size,
    )

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_canonical_hash" for issue in result.issues)


def test_canonical_rejects_non_sha256_hash_metadata() -> None:
    canonical = canonicalize(_artifact())
    malformed = CanonicalArtifact(
        canonical_id=canonical.canonical_id,
        artifact_id=canonical.artifact_id,
        hash=EvidenceHash(algorithm="md5", value="abc", size=canonical.size),
        size=canonical.size,
    )

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_hash_algorithm" for issue in result.issues)
    assert any(issue.code == "invalid_hash_value" for issue in result.issues)


def test_artifact_rejects_raw_evidence_class_string() -> None:
    malformed = replace(_artifact(), evidence_class="secondary")  # type: ignore[arg-type]

    result = validate_artifact(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_evidence_class" for issue in result.issues)


def test_canonical_rejects_raw_evidence_class_string() -> None:
    canonical = canonicalize(_artifact())
    malformed = replace(canonical, evidence_class="secondary")  # type: ignore[arg-type]

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_evidence_class" for issue in result.issues)


def test_provenance_rejects_raw_enum_strings() -> None:
    provenance = EvidenceProvenance(
        origin="source",
        acquisition_method="api",
        integrity="verified",  # type: ignore[arg-type]
        sufficiency="unknown",  # type: ignore[arg-type]
    )

    result = validate_evidence_provenance(provenance)

    assert not result.valid
    assert any(issue.code == "invalid_integrity_status" for issue in result.issues)
    assert any(issue.code == "invalid_evidence_sufficiency" for issue in result.issues)


def test_source_wrong_field_type_returns_invalid_result() -> None:
    malformed = EvidenceSource(
        source_id="source_example",
        type=123,  # type: ignore[arg-type]
        location="file:///source",
    )

    result = validate_source(malformed)

    assert not result.valid
    assert any(issue.code == "missing_source_descriptor" for issue in result.issues)


def test_artifact_non_string_content_returns_invalid_result() -> None:
    artifact = _artifact()
    malformed = replace(artifact, content=123)  # type: ignore[arg-type]

    result = validate_artifact(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_content" for issue in result.issues)


def test_canonical_non_string_id_returns_invalid_result() -> None:
    canonical = canonicalize(_artifact())
    malformed = replace(canonical, canonical_id=123)  # type: ignore[arg-type]

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(issue.code == "invalid_canonical_id" for issue in result.issues)


def test_canonical_validation_checks_provenance() -> None:
    canonical = canonicalize(_artifact())
    malformed = replace(
        canonical,
        provenance=EvidenceProvenance(origin="", acquisition_method="api"),
    )

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(issue.code == "missing_origin" for issue in result.issues)


def test_invalid_provenance_shape_returns_validation_issue() -> None:
    result = validate_evidence_provenance(123)  # type: ignore[arg-type]

    assert not result.valid
    assert any(issue.code == "invalid_provenance" for issue in result.issues)


def test_invalid_custody_entry_returns_validation_issue() -> None:
    provenance = EvidenceProvenance(
        origin="source",
        acquisition_method="api",
        chain_of_custody=(None,),  # type: ignore[arg-type]
    )

    result = validate_evidence_provenance(provenance)

    assert not result.valid
    assert any(issue.code == "invalid_custody_entry" for issue in result.issues)


def test_wrong_source_model_type_returns_invalid_result() -> None:
    result = validate_source(123)  # type: ignore[arg-type]

    assert not result.valid
    assert any(issue.code == "invalid_source" for issue in result.issues)


def test_wrong_artifact_model_type_returns_invalid_result() -> None:
    result = validate_artifact(123)  # type: ignore[arg-type]

    assert not result.valid
    assert any(issue.code == "invalid_artifact" for issue in result.issues)


def test_wrong_canonical_model_type_returns_invalid_result() -> None:
    result = validate_canonical(123)  # type: ignore[arg-type]

    assert not result.valid
    assert any(
        issue.code == "invalid_canonical_artifact" for issue in result.issues
    )


def test_end_to_end_validator_rejects_wrong_artifact_type() -> None:
    result = validate_evidence(123)  # type: ignore[arg-type]

    assert not result.valid
    assert any(issue.code == "invalid_artifact" for issue in result.issues)


def test_canonical_requires_artifact_reference() -> None:
    canonical = canonicalize(_artifact())
    malformed = replace(canonical, artifact_id="")

    result = validate_canonical(malformed)

    assert not result.valid
    assert any(
        issue.code == "invalid_artifact_reference" for issue in result.issues
    )
