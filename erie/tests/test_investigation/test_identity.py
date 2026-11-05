"""Tests for investigation identity — deterministic, no UUIDs, no storage ids."""

from __future__ import annotations

import hashlib

from erie.investigation.identity import (
    CANONICAL_INVESTIGATION_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    canonical_investigation_id,
    investigation_identity,
    is_canonical_investigation_id,
    is_investigation_id,
    normalize_investigation_id,
)
from erie.investigation.models import InvestigationIdentity


class TestInvestigationId:
    def test_is_investigation_id_rejects_empty(self) -> None:
        assert not is_investigation_id("")
        assert not is_investigation_id("   ")
        assert not is_investigation_id(None)

    def test_is_investigation_acceptes_nonempty(self) -> None:
        assert is_investigation_id("investigation-001")
        assert is_investigation_id("inv-abc-123")

    def test_normalize_lowercases_and_collapses(self) -> None:
        assert normalize_investigation_id("  INV-ABC  123  ") == "inv-abc 123"

    def test_normalize_handles_none(self) -> None:
        assert normalize_investigation_id(None) == ""
        assert normalize_investigation_id("  ") == ""


class TestCanonicalInvestigationId:
    def test_format(self) -> None:
        cid = canonical_investigation_id("investigation-001")
        assert cid.startswith(CANONICAL_INVESTIGATION_PREFIX)
        assert len(cid) == len(CANONICAL_INVESTIGATION_PREFIX) + 16

    def test_deterministic_same_input(self) -> None:
        assert canonical_investigation_id("investigation-001") == canonical_investigation_id(
            "investigation-001"
        )

    def test_stable_across_runs(self) -> None:
        payload = "investigation-001" + SEPARATOR + str(SCHEMA_VERSION)
        expected = CANONICAL_INVESTIGATION_PREFIX + hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()[:16]
        assert canonical_investigation_id("investigation-001") == expected

    def test_different_input_different_id(self) -> None:
        assert canonical_investigation_id("a") != canonical_investigation_id("b")

    def test_normalizes_before_deriving(self) -> None:
        # Normalization makes "A  B" and "a b" produce the same canonical id.
        assert canonical_investigation_id("A  B") == canonical_investigation_id("a b")

    def test_schema_version_affects_id(self) -> None:
        v1 = canonical_investigation_id("x", schema_version=1)
        v2 = canonical_investigation_id("x", schema_version=2)
        assert v1 != v2

    def test_rejects_empty(self) -> None:
        import pytest
        with pytest.raises(ValueError, match="non-empty"):
            canonical_investigation_id("")

    def test_is_canonical_investigation_id(self) -> None:
        assert is_canonical_investigation_id("investigation_deadbeef1234abcd")
        assert not is_canonical_investigation_id("entity_abc")
        assert not is_canonical_investigation_id("")
        assert not is_canonical_investigation_id(None)


class TestInvestigationIdentity:
    def test_returns_both_ids(self) -> None:
        identity = investigation_identity("investigation-001")
        assert isinstance(identity, InvestigationIdentity)
        assert identity.investigation_id == "investigation-001"
        assert identity.canonical_id.startswith("investigation_")

    def test_no_uuids_in_identity(self) -> None:
        identity = investigation_identity("my-investigation")
        assert "-" not in identity.canonical_id[len(CANONICAL_INVESTIGATION_PREFIX):] or \
            not identity.canonical_id[len(CANONICAL_INVESTIGATION_PREFIX):].replace("-", "").isalnum()
