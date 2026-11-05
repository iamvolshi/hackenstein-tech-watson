"""Tests for context identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.context.exceptions import ContextIdentityError
from erie.context.identity import (
    CONTEXT_PREFIX,
    canonical_context_id,
    context_identity,
    is_context_id,
    normalize_investigation_id,
)
from erie.context.models import ContextWindowKind


class TestIsContextId:
    def test_valid_prefix(self) -> None:
        assert is_context_id("context_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_context_id("session_abc")
        assert not is_context_id("memory_abc")
        assert not is_context_id("")

    def test_rejects_none(self) -> None:
        assert not is_context_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_id("  CASE_ABC  ") == "case_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_id(None) == ""
        assert normalize_investigation_id("") == ""


class TestCanonicalContextId:
    def test_deterministic(self) -> None:
        iid = "case-abcd1234"
        assert canonical_context_id(iid, ContextWindowKind.FOCUSED) == canonical_context_id(
            iid, ContextWindowKind.FOCUSED
        )

    def test_different_investigations_differ(self) -> None:
        assert canonical_context_id("case_aaa", ContextWindowKind.FOCUSED) != canonical_context_id(
            "case_bbb", ContextWindowKind.FOCUSED
        )

    def test_different_windows_differ(self) -> None:
        assert canonical_context_id(
            "case_1", ContextWindowKind.FOCUSED
        ) != canonical_context_id("case_1", ContextWindowKind.TEMPORAL)

    def test_prefix(self) -> None:
        assert canonical_context_id("case_1", ContextWindowKind.FOCUSED).startswith(
            CONTEXT_PREFIX
        )

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ContextIdentityError, match="required"):
            canonical_context_id("", ContextWindowKind.FOCUSED)

    def test_rejects_invalid_window(self) -> None:
        with pytest.raises(ContextIdentityError, match="invalid"):
            canonical_context_id("case_1", "bogus")  # type: ignore[arg-type]


class TestContextIdentity:
    def test_bundle_fields(self) -> None:
        identity = context_identity("case_1", ContextWindowKind.DECISION)
        assert identity.investigation_id == "case_1"
        assert identity.window_kind == ContextWindowKind.DECISION
        assert identity.context_id == canonical_context_id(
            "case_1", ContextWindowKind.DECISION
        )

    def test_reproducible(self) -> None:
        assert context_identity("case_1", ContextWindowKind.FOCUSED) == context_identity(
            "case_1", ContextWindowKind.FOCUSED
        )
