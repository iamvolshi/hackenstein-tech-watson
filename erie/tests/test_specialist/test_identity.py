"""Tests for specialist identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.specialist.exceptions import SpecialistIdentityError
from erie.specialist.identity import (
    SPECIALIST_PREFIX,
    canonical_specialist_id,
    is_specialist_id,
    normalize_agent_id,
    specialist_identity,
)
from erie.specialist.models import SpecialistProfile


class TestIsSpecialistId:
    def test_valid_prefix(self) -> None:
        assert is_specialist_id("specialist_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_specialist_id("agent_abc")
        assert not is_specialist_id("runtime_abc")
        assert not is_specialist_id("")

    def test_rejects_none(self) -> None:
        assert not is_specialist_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_agent_id("  AGENT_ABC  ") == "agent_abc"

    def test_empty(self) -> None:
        assert normalize_agent_id(None) == ""
        assert normalize_agent_id("") == ""


class TestCanonicalSpecialistId:
    def test_deterministic(self) -> None:
        aid = "agent_abcd1234"
        assert canonical_specialist_id(
            aid, SpecialistProfile.EVIDENCE_ANALYST
        ) == canonical_specialist_id(aid, SpecialistProfile.EVIDENCE_ANALYST)

    def test_different_agents_differ(self) -> None:
        assert canonical_specialist_id(
            "agent_aaa", SpecialistProfile.EVIDENCE_ANALYST
        ) != canonical_specialist_id("agent_bbb", SpecialistProfile.EVIDENCE_ANALYST)

    def test_different_profiles_differ(self) -> None:
        assert canonical_specialist_id(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST
        ) != canonical_specialist_id("agent_1", SpecialistProfile.REASONING_SPECIALIST)

    def test_prefix(self) -> None:
        assert canonical_specialist_id(
            "agent_1", SpecialistProfile.EVIDENCE_ANALYST
        ).startswith(SPECIALIST_PREFIX)

    def test_rejects_empty_agent(self) -> None:
        with pytest.raises(SpecialistIdentityError, match="required"):
            canonical_specialist_id("", SpecialistProfile.EVIDENCE_ANALYST)

    def test_rejects_invalid_profile(self) -> None:
        with pytest.raises(SpecialistIdentityError, match="invalid"):
            canonical_specialist_id("agent_1", "bogus")  # type: ignore[arg-type]


class TestSpecialistIdentity:
    def test_bundle_fields(self) -> None:
        identity = specialist_identity("agent_1", SpecialistProfile.POLICY_SPECIALIST)
        assert identity.agent_id == "agent_1"
        assert identity.profile == SpecialistProfile.POLICY_SPECIALIST
        assert identity.specialist_id == canonical_specialist_id(
            "agent_1", SpecialistProfile.POLICY_SPECIALIST
        )

    def test_reproducible(self) -> None:
        assert specialist_identity(
            "agent_1", SpecialistProfile.PLANNING_SPECIALIST
        ) == specialist_identity("agent_1", SpecialistProfile.PLANNING_SPECIALIST)
