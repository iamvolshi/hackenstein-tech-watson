"""Tests for explanation identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.explanation.exceptions import ExplanationIdentityError
from erie.explanation.identity import (
    EXPLANATION_PREFIX,
    canonical_explanation_id,
    explanation_identity,
    is_explanation_id,
    normalize_reference,
)


class TestIsExplanationId:
    def test_valid_prefix(self) -> None:
        assert is_explanation_id("explanation_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_explanation_id("decision_abc")
        assert not is_explanation_id("strategy_abc")
        assert not is_explanation_id("")

    def test_rejects_none(self) -> None:
        assert not is_explanation_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_reference("  DECISION_ABC  ") == "decision_abc"

    def test_empty(self) -> None:
        assert normalize_reference(None) == ""
        assert normalize_reference("") == ""


class TestCanonicalExplanationId:
    def test_deterministic(self) -> None:
        ref = "decision_abcd1234"
        assert canonical_explanation_id(ref) == canonical_explanation_id(ref)

    def test_different_roots_differ(self) -> None:
        assert canonical_explanation_id("decision_aaa") != canonical_explanation_id(
            "decision_bbb"
        )

    def test_prefix(self) -> None:
        assert canonical_explanation_id("decision_abc").startswith(EXPLANATION_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(ExplanationIdentityError, match="required"):
            canonical_explanation_id("")
        with pytest.raises(ExplanationIdentityError, match="required"):
            canonical_explanation_id("   ")


class TestExplanationIdentity:
    def test_bundle_fields(self) -> None:
        identity = explanation_identity("decision_1")
        assert identity.root_reference == "decision_1"
        assert identity.explanation_id == canonical_explanation_id("decision_1")

    def test_reproducible(self) -> None:
        assert explanation_identity("decision_1") == explanation_identity("decision_1")
