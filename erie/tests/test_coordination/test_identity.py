"""Tests for coordination identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.coordination.exceptions import CoordinationIdentityError
from erie.coordination.identity import (
    COORDINATION_PREFIX,
    canonical_coordination_id,
    coordination_identity,
    is_coordination_id,
    normalize_objective_id,
)


class TestIsCoordinationId:
    def test_valid_prefix(self) -> None:
        assert is_coordination_id("coordination_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_coordination_id("workflow_abc")
        assert not is_coordination_id("decision_abc")
        assert not is_coordination_id("")

    def test_rejects_none(self) -> None:
        assert not is_coordination_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_objective_id("  OBJ_ABC  ") == "obj_abc"

    def test_empty(self) -> None:
        assert normalize_objective_id(None) == ""
        assert normalize_objective_id("") == ""


class TestCanonicalCoordinationId:
    def test_deterministic(self) -> None:
        oid = "objective_abcd1234"
        assert canonical_coordination_id(oid) == canonical_coordination_id(oid)

    def test_different_objectives_differ(self) -> None:
        assert canonical_coordination_id("objective_aaa") != canonical_coordination_id(
            "objective_bbb"
        )

    def test_prefix(self) -> None:
        assert canonical_coordination_id("objective_abc").startswith(
            COORDINATION_PREFIX
        )

    def test_rejects_empty(self) -> None:
        with pytest.raises(CoordinationIdentityError, match="required"):
            canonical_coordination_id("")
        with pytest.raises(CoordinationIdentityError, match="required"):
            canonical_coordination_id("   ")


class TestCoordinationIdentity:
    def test_bundle_fields(self) -> None:
        identity = coordination_identity("objective_1")
        assert identity.objective_id == "objective_1"
        assert identity.coordination_id == canonical_coordination_id("objective_1")

    def test_reproducible(self) -> None:
        assert coordination_identity("objective_1") == coordination_identity("objective_1")
