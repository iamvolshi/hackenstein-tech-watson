"""Tests for deterministic claim identity (claimEngine.js:41-43,64-68)."""

from __future__ import annotations

import hashlib

import pytest

from erie.claims.identity import claim_id, is_stable


def sha256_prefix_of(text: str) -> str:
    """Independent reimplementation of SHERLOCK's claimId algorithm."""
    payload = str(text or "").lower().strip().encode("utf-8")
    return f"claim_{hashlib.sha256(payload).hexdigest()[:16]}"


class TestClaimIdDeterminism:
    def test_matches_sherlock_algorithm(self) -> None:
        stmt = "The system is reliable under load"
        assert claim_id(stmt) == sha256_prefix_of(stmt)

    def test_deterministic(self) -> None:
        stmt = "Evidence must corroborate all claims."
        assert claim_id(stmt) == claim_id(stmt)

    def test_whitespace_insensitive(self) -> None:
        a = "  The system is reliable under load  "
        b = "The system is reliable under load"
        assert claim_id(a) == claim_id(b)

    def test_case_insensitive(self) -> None:
        a = "The System Is Reliable Under Load"
        b = "the system is reliable under load"
        assert claim_id(a) == claim_id(b)

    def test_empty_string_is_stable(self) -> None:
        expected = hashlib.sha256(b"").hexdigest()[:16]
        assert claim_id("") == f"claim_{expected}"

    def test_none_coerces_to_empty(self) -> None:
        expected = hashlib.sha256(b"").hexdigest()[:16]
        assert claim_id(None) == f"claim_{expected}"
        assert claim_id(None) == claim_id("")


class TestIsStable:
    def test_non_empty(self) -> None:
        assert is_stable("a real claim about the artifact")

    def test_none_is_unstable(self) -> None:
        assert is_stable(None) is False

    def test_empty_is_unstable(self) -> None:
        assert is_stable("") is False

    def test_whitespace_only_is_unstable(self) -> None:
        assert is_stable("   ") is False

    @pytest.mark.parametrize("value", [None, "", "   ", 0, []])
    def test_falsy_values_unstable(self, value: object) -> None:
        assert is_stable(value) is False  # type: ignore[arg-type]
