"""Tests for capability identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.capability.exceptions import CapabilityIdentityError
from erie.capability.identity import (
    CAPABILITY_PREFIX,
    canonical_capability_id,
    capability_identity,
    is_capability_id,
    normalize_capability_name,
)


class TestIsCapabilityId:
    def test_valid_prefix(self) -> None:
        assert is_capability_id("capability_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_capability_id("objective_abc")
        assert not is_capability_id("context_abc")
        assert not is_capability_id("")

    def test_rejects_none(self) -> None:
        assert not is_capability_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_capability_name("  Assessment  ") == "assessment"

    def test_empty(self) -> None:
        assert normalize_capability_name(None) == ""
        assert normalize_capability_name("") == ""


class TestCanonicalCapabilityId:
    def test_deterministic(self) -> None:
        name = "assessment"
        assert canonical_capability_id(name) == canonical_capability_id(name)

    def test_different_names_differ(self) -> None:
        assert canonical_capability_id("assessment") != canonical_capability_id("planning")

    def test_prefix(self) -> None:
        assert canonical_capability_id("assessment").startswith(CAPABILITY_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(CapabilityIdentityError, match="required"):
            canonical_capability_id("")
        with pytest.raises(CapabilityIdentityError, match="required"):
            canonical_capability_id("   ")


class TestCapabilityIdentity:
    def test_bundle_fields(self) -> None:
        identity = capability_identity("assessment")
        assert identity.capability_name == "assessment"
        assert identity.capability_id == canonical_capability_id("assessment")

    def test_reproducible(self) -> None:
        assert capability_identity("reasoning") == capability_identity("reasoning")
