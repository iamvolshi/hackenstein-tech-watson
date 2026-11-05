"""Tests for session identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.session.exceptions import SessionIdentityError
from erie.session.identity import (
    SESSION_PREFIX,
    canonical_session_id,
    is_session_id,
    normalize_investigation_id,
    session_identity,
)


class TestIsSessionId:
    def test_valid_prefix(self) -> None:
        assert is_session_id("session_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_session_id("investigation_abc")
        assert not is_session_id("workflow_abc")
        assert not is_session_id("")

    def test_rejects_none(self) -> None:
        assert not is_session_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_id("  CASE_ABC  ") == "case_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_id(None) == ""
        assert normalize_investigation_id("") == ""


class TestCanonicalSessionId:
    def test_deterministic(self) -> None:
        iid = "case-abcd1234"
        assert canonical_session_id(iid) == canonical_session_id(iid)

    def test_different_investigations_differ(self) -> None:
        assert canonical_session_id("case_aaa") != canonical_session_id("case_bbb")

    def test_prefix(self) -> None:
        assert canonical_session_id("case_abc").startswith(SESSION_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(SessionIdentityError, match="required"):
            canonical_session_id("")
        with pytest.raises(SessionIdentityError, match="required"):
            canonical_session_id("   ")


class TestSessionIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        identity = session_identity(inv)
        assert identity.investigation_id == inv.investigation_id
        assert identity.investigation_canonical_id == inv.canonical_id
        assert identity.session_id == canonical_session_id(inv.investigation_id)

    def test_rejects_missing_investigation_id(self) -> None:
        class _Broken:
            investigation_id = ""
            canonical_id = "investigation_x"

        with pytest.raises(SessionIdentityError, match="required"):
            session_identity(_Broken())  # type: ignore[arg-type]
