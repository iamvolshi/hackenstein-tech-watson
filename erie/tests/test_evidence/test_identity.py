"""Tests for deterministic evidence identity.

Identity is a pure function of content and lineage — no UUIDs, timestamps,
storage location, or Firestore ids (OCME-009 §Identity).
"""

from __future__ import annotations

import hashlib

import pytest

from erie.evidence.identity import (
    IDENTITY_HASH_LENGTH,
    artifact_id,
    canonical_id,
    canonical_id_from_hash,
    content_fingerprint,
    content_hash,
    is_source_stable,
    source_id,
)


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _truncate(digest: str) -> str:
    return digest[:IDENTITY_HASH_LENGTH]


class TestSourceId:
    def test_deterministic_and_matches_algorithm(self) -> None:
        descriptor = "document:file:///reports/q4.pdf"
        expected = "source_" + _truncate(_sha256_hex(descriptor.lower()))
        assert source_id("document", "file:///reports/q4.pdf") == expected

    def test_case_insensitive_descriptor(self) -> None:
        assert source_id("Document", "FILE:///REPORTS/Q4.PDF") == source_id(
            "document", "file:///reports/q4.pdf"
        )

    def test_different_descriptors_differ(self) -> None:
        assert source_id("a", "x") != source_id("a", "y")
        assert source_id("a", "x") != source_id("b", "x")

    def test_prefix(self) -> None:
        assert source_id("doc", "loc").startswith("source_")

    @pytest.mark.parametrize("t,loc", [("", "loc"), ("doc", ""), ("", ""), ("  ", "loc")])
    def test_is_source_stable_false(self, t: str, loc: str) -> None:
        assert is_source_stable(t, loc) is False

    def test_is_source_stable_true(self) -> None:
        assert is_source_stable("document", "file:///x.pdf") is True


class TestContentFingerprint:
    def test_matches_sherlock_checksum(self) -> None:
        content = "hello evidence"
        expected = _truncate(_sha256_hex(content))
        fp = content_fingerprint(content)
        assert fp.value == expected
        assert fp.algorithm == "sha256"
        assert fp.size == len(content.encode("utf-8"))

    def test_empty_content(self) -> None:
        fp = content_fingerprint("")
        assert fp.value == _truncate(_sha256_hex(""))
        assert fp.size == 0

    def test_none_content(self) -> None:
        fp = content_fingerprint(None)
        assert fp == content_fingerprint("")

    def test_distinct_content_distinct_fingerprint(self) -> None:
        assert content_fingerprint("a").value != content_fingerprint("b").value


class TestContentHash:
    def test_full_sha256(self) -> None:
        content = "evidence body"
        h = content_hash(content)
        assert h.value == _sha256_hex(content)
        assert h.algorithm == "sha256"
        assert h.size == len(content.encode("utf-8"))

    def test_str_returns_value(self) -> None:
        h = content_hash("content")
        assert str(h) == h.value

    def test_empty(self) -> None:
        assert content_hash("").value == _sha256_hex("")


class TestArtifactId:
    def test_deterministic(self) -> None:
        sid = source_id("document", "file:///r.pdf")
        fp = content_fingerprint("body")
        aid = artifact_id(sid, fp)
        assert aid == "artifact_" + _truncate(_sha256_hex(f"{sid}|{fp.value}"))

    def test_identical_inputs_identical_id(self) -> None:
        a = artifact_id("source_x", content_fingerprint("same"))
        b = artifact_id("source_x", content_fingerprint("same"))
        assert a == b

    def test_empty_source_id_rejected(self) -> None:
        with pytest.raises(ValueError):
            artifact_id("", content_fingerprint("body"))


class TestCanonicalId:
    def test_from_content(self) -> None:
        content = "canonical payload"
        h = content_hash(content)
        expected = "canonical_" + _truncate(_sha256_hex(f"{h.value}:{h.size}"))
        assert canonical_id(content) == expected

    def test_from_hash(self) -> None:
        h = content_hash("payload")
        expected = canonical_id_from_hash(h.value, h.size)
        assert expected.startswith("canonical_")
        assert canonical_id_from_hash(h.value, h.size) == "canonical_" + _truncate(
            _sha256_hex(f"{h.value}:{h.size}")
        )

    def test_same_content_same_canonical(self) -> None:
        assert canonical_id("same") == canonical_id("same")

    def test_different_content_different_canonical(self) -> None:
        assert canonical_id("a") != canonical_id("b")

    def test_empty_content(self) -> None:
        empty = content_hash("")
        assert canonical_id("") == canonical_id_from_hash(empty.value, empty.size)
        assert canonical_id("").startswith("canonical_")
