"""Tests for policy identity — deterministic, no UUIDs, no timestamps."""

from __future__ import annotations

import hashlib

from erie.policy.identity import (
    IDENTITY_HASH_LENGTH,
    POLICY_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    SET_PREFIX,
    canonical_policy_id,
    canonical_set_id,
    is_policy_id,
    is_set_id,
    normalize_policy_id,
    policy_identity,
    set_identity,
)
from erie.policy.models import Policy, PolicySet


class TestPolicyId:
    def test_is_policy_id(self) -> None:
        assert is_policy_id("policy_abc123")
        assert not is_policy_id("policy_set_abc")
        assert not is_policy_id("")
        assert not is_policy_id(None)

    def test_is_set_id(self) -> None:
        assert is_set_id("policy_set_abc123")
        assert not is_set_id("policy_abc")
        assert not is_set_id("")
        assert not is_set_id(None)

    def test_normalize_lowercases_and_collapses(self) -> None:
        assert normalize_policy_id("  POLICY-ABC  123  ") == "policy-abc 123"
        assert normalize_policy_id(None) == ""

    def test_canonical_policy_id_format(self) -> None:
        cid  = canonical_policy_id("my-policy")
        assert cid.startswith(POLICY_PREFIX)
        assert len(cid) == len(POLICY_PREFIX) + IDENTITY_HASH_LENGTH

    def test_canonical_set_id_format(self) -> None:
        cid = canonical_set_id("my-set")
        assert cid.startswith(SET_PREFIX)
        assert len(cid) == len(SET_PREFIX) + IDENTITY_HASH_LENGTH

    def test_deterministic_same_input(self) -> None:
        assert canonical_policy_id("my-policy") == canonical_policy_id("my-policy")
        assert canonical_set_id("my-set") == canonical_set_id("my-set")

    def test_stable_across_runs(self) -> None:
        payload = "my-policy" + SEPARATOR + str(SCHEMA_VERSION)
        expected = POLICY_PREFIX + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:IDENTITY_HASH_LENGTH]
        assert canonical_policy_id("my-policy") == expected

    def test_normalizes_before_deriving(self) -> None:
        assert canonical_policy_id("A  B") == canonical_policy_id("a b")

    def test_schema_version_affects_id(self) -> None:
        v1 = canonical_policy_id("x", schema_version=1)
        v2 = canonical_policy_id("x", schema_version=2)
        assert v1 != v2

    def test_rejects_empty(self) -> None:
        import pytest
        with pytest.raises(ValueError, match="required"):
            canonical_policy_id("")
        with pytest.raises(ValueError, match="required"):
            canonical_set_id("")


class TestPolicyIdentity:
    def test_policy_identity(self) -> None:
        policy = Policy(policy_id="test-policy", name="Test", version=1)
        pid, cid = policy_identity(policy)
        assert pid == "test-policy"
        assert cid.startswith("policy_")
        assert cid == canonical_policy_id("test-policy")

    def test_set_identity(self) -> None:
        policy_set = PolicySet(set_id="test-set", name="Test Set")
        sid, cid = set_identity(policy_set)
        assert sid == "test-set"
        assert cid.startswith("policy_set_")
        assert cid == canonical_set_id("test-set")