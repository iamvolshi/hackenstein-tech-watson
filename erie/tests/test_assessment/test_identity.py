"""Tests for assessment identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.assessment.exceptions import AssessmentIdentityError
from erie.assessment.identity import (
    ASSESSMENT_PREFIX,
    canonical_assessment_id,
    is_assessment_id,
    normalize_investigation_canonical_id,
)
from erie.investigation import create_investigation


class TestIsAssessmentId:
    def test_valid_prefix(self) -> None:
        assert is_assessment_id("assessment_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_assessment_id("investigation_abc")
        assert not is_assessment_id("reasoning_abc")
        assert not is_assessment_id("")

    def test_rejects_none(self) -> None:
        assert not is_assessment_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_canonical_id("  INVESTIGATION_ABC  ") == "investigation_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_canonical_id(None) == ""
        assert normalize_investigation_canonical_id("") == ""


class TestCanonicalAssessmentId:
    def test_deterministic(self) -> None:
        cid = "investigation_abcd1234"
        assert canonical_assessment_id(cid) == canonical_assessment_id(cid)

    def test_different_investigation_differs(self) -> None:
        assert canonical_assessment_id("investigation_aaa") != canonical_assessment_id(
            "investigation_bbb"
        )

    def test_prefix(self) -> None:
        cid = canonical_assessment_id("investigation_abc")
        assert cid.startswith(ASSESSMENT_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(AssessmentIdentityError, match="required"):
            canonical_assessment_id("")
        with pytest.raises(AssessmentIdentityError, match="required"):
            canonical_assessment_id("   ")

    def test_reproducible_across_calls(self) -> None:
        inv = create_investigation("case-repro")
        first = canonical_assessment_id(inv.canonical_id)
        second = canonical_assessment_id(inv.canonical_id)
        assert first == second


class TestAssessmentIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        identity = assessment_identity_helper(inv)
        assert identity.investigation_id == inv.investigation_id
        assert identity.investigation_canonical_id == inv.canonical_id
        assert identity.assessment_id == canonical_assessment_id(inv.canonical_id)

    def test_rejects_missing_canonical(self) -> None:
        # A malformed investigation without a canonical id must raise.
        class _Broken:
            investigation_id = "x"
            canonical_id = ""

        with pytest.raises(AssessmentIdentityError, match="required"):
            from erie.assessment.identity import assessment_identity

            assessment_identity(_Broken())  # type: ignore[arg-type]


def assessment_identity_helper(inv: object):
    from erie.assessment.identity import assessment_identity

    return assessment_identity(inv)  # type: ignore[arg-type]
