"""Tests for governance identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.governance.exceptions import GovernanceIdentityError
from erie.governance.identity import (
    CAPABILITY_PREFIX,
    GOVERNANCE_PREFIX,
    canonical_governance_id,
    is_capability_id,
    is_governance_id,
    is_runtime_id,
    is_session_id,
    normalize_policy_name,
    normalize_runtime_id,
)
from erie.governance.models import GovernanceIdentity
from erie.governance.validation import validate_governance_identity


class TestIsGovernanceId:
    def test_valid_prefix(self) -> None:
        assert is_governance_id("governance_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_governance_id("runtime_abc")
        assert not is_governance_id("workflow_abc")
        assert not is_governance_id("")
        assert not is_governance_id(None)


class TestReferenceIdPrefixes:
    def test_runtime(self) -> None:
        assert is_runtime_id("runtime_1")
        assert not is_runtime_id("session_1")
        assert not is_runtime_id(None)

    def test_session(self) -> None:
        assert is_session_id("session_1")
        assert not is_session_id("runtime_1")
        assert not is_session_id(None)

    def test_capability(self) -> None:
        assert is_capability_id("capability_1")
        assert not is_capability_id("runtime_1")
        assert not is_capability_id(None)

    def test_prefixes(self) -> None:
        assert CAPABILITY_PREFIX == "capability_"
        assert GOVERNANCE_PREFIX == "governance_"


class TestNormalize:
    def test_runtime_lowercases_and_strips(self) -> None:
        assert normalize_runtime_id("  RUNTIME_ABC  ") == "runtime_abc"

    def test_runtime_empty(self) -> None:
        assert normalize_runtime_id(None) == ""
        assert normalize_runtime_id("") == ""

    def test_policy_name_strips(self) -> None:
        assert normalize_policy_name("  compliance  ") == "compliance"

    def test_policy_name_empty(self) -> None:
        assert normalize_policy_name(None) == ""
        assert normalize_policy_name("") == ""


class TestCanonicalGovernanceId:
    def test_deterministic(self) -> None:
        assert canonical_governance_id(
            "runtime_1", "compliance"
        ) == canonical_governance_id("runtime_1", "compliance")

    def test_different_runtimes_differ(self) -> None:
        assert canonical_governance_id(
            "runtime_aaa", "compliance"
        ) != canonical_governance_id("runtime_bbb", "compliance")

    def test_different_policy_names_differ(self) -> None:
        assert canonical_governance_id(
            "runtime_1", "compliance"
        ) != canonical_governance_id("runtime_1", "security")

    def test_prefix(self) -> None:
        assert canonical_governance_id("runtime_1", "compliance").startswith(
            GOVERNANCE_PREFIX
        )

    def test_rejects_empty_runtime(self) -> None:
        with pytest.raises(GovernanceIdentityError, match="required"):
            canonical_governance_id("", "compliance")

    def test_rejects_empty_policy_name(self) -> None:
        with pytest.raises(GovernanceIdentityError, match="required"):
            canonical_governance_id("runtime_1", "")


class TestGovernanceIdentity:
    def test_bundle_fields(self) -> None:
        identity = governance_identity("runtime_1", "compliance")
        assert isinstance(identity, GovernanceIdentity)
        assert identity.runtime_id == "runtime_1"
        assert identity.policy_name == "compliance"
        assert identity.governance_id == canonical_governance_id(
            "runtime_1", "compliance"
        )

    def test_reproducible(self) -> None:
        assert governance_identity(
            "runtime_1", "compliance"
        ) == governance_identity("runtime_1", "compliance")

    def test_identity_bundle_validates(self) -> None:
        identity = governance_identity("runtime_1", "compliance")
        assert validate_governance_identity(identity).valid


def governance_identity(runtime_id: str, policy_name: str) -> GovernanceIdentity:
    from erie.governance.identity import governance_identity as _gi

    return _gi(runtime_id, policy_name)
