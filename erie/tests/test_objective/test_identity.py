"""Tests for objective identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.objective.exceptions import ObjectiveIdentityError
from erie.objective.identity import (
    OBJECTIVE_PREFIX,
    canonical_objective_id,
    is_objective_id,
    normalize_investigation_id,
    objective_identity,
)
from erie.objective.models import ObjectiveKind


class TestIsObjectiveId:
    def test_valid_prefix(self) -> None:
        assert is_objective_id("objective_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_objective_id("context_abc")
        assert not is_objective_id("session_abc")
        assert not is_objective_id("")

    def test_rejects_none(self) -> None:
        assert not is_objective_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_id("  CASE_ABC  ") == "case_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_id(None) == ""
        assert normalize_investigation_id("") == ""


class TestCanonicalObjectiveId:
    def test_deterministic(self) -> None:
        iid = "case-abcd1234"
        assert canonical_objective_id(iid, ObjectiveKind.RESOLVE_INVESTIGATION) == (
            canonical_objective_id(iid, ObjectiveKind.RESOLVE_INVESTIGATION)
        )

    def test_different_investigations_differ(self) -> None:
        assert canonical_objective_id(
            "case_aaa", ObjectiveKind.RESOLVE_INVESTIGATION
        ) != canonical_objective_id("case_bbb", ObjectiveKind.RESOLVE_INVESTIGATION)

    def test_different_kinds_differ(self) -> None:
        assert canonical_objective_id(
            "case_1", ObjectiveKind.RESOLVE_INVESTIGATION
        ) != canonical_objective_id("case_1", ObjectiveKind.ESTABLISH_CHRONOLOGY)

    def test_prefix(self) -> None:
        assert canonical_objective_id(
            "case_1", ObjectiveKind.RESOLVE_INVESTIGATION
        ).startswith(OBJECTIVE_PREFIX)

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ObjectiveIdentityError, match="required"):
            canonical_objective_id("", ObjectiveKind.RESOLVE_INVESTIGATION)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ObjectiveIdentityError, match="invalid"):
            canonical_objective_id("case_1", "bogus")  # type: ignore[arg-type]


class TestObjectiveIdentity:
    def test_bundle_fields(self) -> None:
        identity = objective_identity("case_1", ObjectiveKind.COMPLETE_WORKFLOW)
        assert identity.investigation_id == "case_1"
        assert identity.objective_kind == ObjectiveKind.COMPLETE_WORKFLOW
        assert identity.objective_id == canonical_objective_id(
            "case_1", ObjectiveKind.COMPLETE_WORKFLOW
        )

    def test_reproducible(self) -> None:
        assert objective_identity(
            "case_1", ObjectiveKind.STRENGTHEN_EVIDENCE
        ) == objective_identity("case_1", ObjectiveKind.STRENGTHEN_EVIDENCE)
