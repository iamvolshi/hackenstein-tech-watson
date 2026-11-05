"""Tests for reasoning identity — deterministic, no UUIDs, no timestamps."""

from __future__ import annotations

import hashlib

import pytest

from erie.investigation.identity import canonical_investigation_id
from erie.investigation.models import Investigation
from erie.reasoning.identity import (
    REASONING_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    canonical_reasoning_id,
    is_reasoning_id,
    normalize_investigation_canonical_id,
    reasoning_identity,
)


class TestReasoningId:
    def test_format(self) -> None:
        rid = canonical_reasoning_id("investigation_abc123")
        assert rid.startswith(REASONING_PREFIX)
        assert len(rid) == len(REASONING_PREFIX) + 16

    def test_deterministic(self) -> None:
        assert canonical_reasoning_id("investigation_abc") == canonical_reasoning_id(
            "investigation_abc"
        )

    def test_stable_across_runs(self) -> None:
        payload = "investigation_abc" + SEPARATOR + str(SCHEMA_VERSION)
        expected = REASONING_PREFIX + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        assert canonical_reasoning_id("investigation_abc") == expected

    def test_different_input_different_id(self) -> None:
        assert canonical_reasoning_id("investigation_a") != canonical_reasoning_id(
            "investigation_b"
        )

    def test_normalizes_canonical_id(self) -> None:
        assert canonical_reasoning_id("Investigation_ABC") == canonical_reasoning_id(
            "investigation_abc"
        )

    def test_schema_version_affects_id(self) -> None:
        v1 = canonical_reasoning_id("investigation_x", schema_version=1)
        v2 = canonical_reasoning_id("investigation_x", schema_version=2)
        assert v1 != v2

    def test_rejects_empty(self) -> None:
        from erie.reasoning.exceptions import ReasoningIdentityError

        with pytest.raises(ReasoningIdentityError, match="required"):
            canonical_reasoning_id("")

    def test_is_reasoning_id(self) -> None:
        assert is_reasoning_id("reasoning_abc123")
        assert not is_reasoning_id("investigation_abc")
        assert not is_reasoning_id("")
        assert not is_reasoning_id(None)


class TestReasoningIdentity:
    def test_from_investigation(self) -> None:
        inv = Investigation(
            investigation_id="my-inv",
            canonical_id=canonical_investigation_id("my-inv"),
        )
        rid, cid = reasoning_identity(inv)
        assert rid.startswith("reasoning_")
        assert cid == inv.canonical_id
        assert rid == canonical_reasoning_id(cid)

    def test_rejects_missing_canonical(self) -> None:
        from erie.investigation.models import CanonicalInvestigation

        canonical = CanonicalInvestigation(
            canonical_id="", investigation_id="x"
        )
        from erie.reasoning.exceptions import ReasoningIdentityError

        with pytest.raises(ReasoningIdentityError):
            reasoning_identity(canonical)


class TestNormalizeCanonicalId:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_canonical_id("  Investigation_ABC  ") == "investigation_abc"

    def test_none(self) -> None:
        assert normalize_investigation_canonical_id(None) == ""
