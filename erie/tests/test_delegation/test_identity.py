"""Tests for delegation identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.delegation.exceptions import DelegationIdentityError
from erie.delegation.identity import (
    DELEGATION_PREFIX,
    canonical_delegation_id,
    delegation_identity,
    is_delegation_id,
    is_participant_id,
    normalize_participant_id,
)
from erie.delegation.models import DelegationIdentity


class TestIsDelegationId:
    def test_valid_prefix(self) -> None:
        assert is_delegation_id("delegation_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_delegation_id("agent_abc")
        assert not is_delegation_id("specialist_abc")
        assert not is_delegation_id("runtime_abc")
        assert not is_delegation_id("")

    def test_rejects_none(self) -> None:
        assert not is_delegation_id(None)


class TestIsParticipantId:
    def test_agent(self) -> None:
        assert is_participant_id("agent_1")

    def test_specialist(self) -> None:
        assert is_participant_id("specialist_2")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_participant_id("objective_1")
        assert not is_participant_id("delegation_1")
        assert not is_participant_id("")
        assert not is_participant_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_participant_id("  AGENT_ABC  ") == "agent_abc"

    def test_empty(self) -> None:
        assert normalize_participant_id(None) == ""
        assert normalize_participant_id("") == ""


class TestCanonicalDelegationId:
    def test_deterministic(self) -> None:
        assert canonical_delegation_id(
            "agent_1", "specialist_2", "objective_1"
        ) == canonical_delegation_id("agent_1", "specialist_2", "objective_1")

    def test_different_sources_differ(self) -> None:
        assert canonical_delegation_id(
            "agent_aaa", "specialist_2", "objective_1"
        ) != canonical_delegation_id("agent_bbb", "specialist_2", "objective_1")

    def test_different_targets_differ(self) -> None:
        assert canonical_delegation_id(
            "agent_1", "specialist_aaa", "objective_1"
        ) != canonical_delegation_id("agent_1", "specialist_bbb", "objective_1")

    def test_different_references_differ(self) -> None:
        assert canonical_delegation_id(
            "agent_1", "specialist_2", "objective_1"
        ) != canonical_delegation_id("agent_1", "specialist_2", "objective_2")

    def test_prefix(self) -> None:
        assert canonical_delegation_id(
            "agent_1", "specialist_2", "objective_1"
        ).startswith(DELEGATION_PREFIX)

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(DelegationIdentityError, match="required"):
            canonical_delegation_id("", "specialist_2", "objective_1")

    def test_rejects_empty_target(self) -> None:
        with pytest.raises(DelegationIdentityError, match="required"):
            canonical_delegation_id("agent_1", "", "objective_1")

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(DelegationIdentityError, match="required"):
            canonical_delegation_id("agent_1", "specialist_2", "")


class TestDelegationIdentity:
    def test_bundle_fields(self) -> None:
        identity = delegation_identity("agent_1", "specialist_2", "objective_1")
        assert isinstance(identity, DelegationIdentity)
        assert identity.source_id == "agent_1"
        assert identity.target_id == "specialist_2"
        assert identity.assignment_reference == "objective_1"
        assert identity.delegation_id == canonical_delegation_id(
            "agent_1", "specialist_2", "objective_1"
        )

    def test_reproducible(self) -> None:
        assert delegation_identity(
            "agent_1", "specialist_2", "objective_1"
        ) == delegation_identity("agent_1", "specialist_2", "objective_1")
