"""Tests for agent identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.agent.exceptions import AgentIdentityError
from erie.agent.identity import (
    AGENT_PREFIX,
    agent_identity,
    canonical_agent_id,
    is_agent_id,
    normalize_agent_name,
)


class TestIsAgentId:
    def test_valid_prefix(self) -> None:
        assert is_agent_id("agent_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_agent_id("runtime_abc")
        assert not is_agent_id("session_abc")
        assert not is_agent_id("")

    def test_rejects_none(self) -> None:
        assert not is_agent_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_agent_name("  Lead Investigator  ") == "lead investigator"

    def test_empty(self) -> None:
        assert normalize_agent_name(None) == ""
        assert normalize_agent_name("") == ""


class TestCanonicalAgentId:
    def test_deterministic(self) -> None:
        name = "investigator"
        assert canonical_agent_id(name) == canonical_agent_id(name)

    def test_different_names_differ(self) -> None:
        assert canonical_agent_id("investigator") != canonical_agent_id("reviewer")

    def test_prefix(self) -> None:
        assert canonical_agent_id("investigator").startswith(AGENT_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(AgentIdentityError, match="required"):
            canonical_agent_id("")
        with pytest.raises(AgentIdentityError, match="required"):
            canonical_agent_id("   ")


class TestAgentIdentity:
    def test_bundle_fields(self) -> None:
        identity = agent_identity("reviewer")
        assert identity.agent_name == "reviewer"
        assert identity.agent_id == canonical_agent_id("reviewer")

    def test_reproducible(self) -> None:
        assert agent_identity("coordinator") == agent_identity("coordinator")
