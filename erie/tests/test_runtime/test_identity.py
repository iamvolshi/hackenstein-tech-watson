"""Tests for runtime identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.runtime.exceptions import RuntimeIdentityError
from erie.runtime.identity import (
    RUNTIME_PREFIX,
    canonical_runtime_id,
    is_runtime_id,
    normalize_session_id,
    runtime_identity,
)


class TestIsRuntimeId:
    def test_valid_prefix(self) -> None:
        assert is_runtime_id("runtime_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_runtime_id("session_abc")
        assert not is_runtime_id("context_abc")
        assert not is_runtime_id("")

    def test_rejects_none(self) -> None:
        assert not is_runtime_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_session_id("  SESSION_ABC  ") == "session_abc"

    def test_empty(self) -> None:
        assert normalize_session_id(None) == ""
        assert normalize_session_id("") == ""


class TestCanonicalRuntimeId:
    def test_deterministic(self) -> None:
        sid = "session_abcd1234"
        assert canonical_runtime_id(sid) == canonical_runtime_id(sid)

    def test_different_sessions_differ(self) -> None:
        assert canonical_runtime_id("session_aaa") != canonical_runtime_id("session_bbb")

    def test_prefix(self) -> None:
        assert canonical_runtime_id("session_abc").startswith(RUNTIME_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(RuntimeIdentityError, match="required"):
            canonical_runtime_id("")
        with pytest.raises(RuntimeIdentityError, match="required"):
            canonical_runtime_id("   ")


class TestRuntimeIdentity:
    def test_bundle_fields(self) -> None:
        identity = runtime_identity("session_1")
        assert identity.session_id == "session_1"
        assert identity.runtime_id == canonical_runtime_id("session_1")

    def test_reproducible(self) -> None:
        assert runtime_identity("session_1") == runtime_identity("session_1")
