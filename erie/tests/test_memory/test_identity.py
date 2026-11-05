"""Tests for memory identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.memory.exceptions import MemoryIdentityError
from erie.memory.identity import (
    MEMORY_PREFIX,
    canonical_memory_id,
    is_memory_id,
    memory_identity,
)
from erie.memory.models import MemoryScope


class TestIsMemoryId:
    def test_valid_prefix(self) -> None:
        assert is_memory_id("memory_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_memory_id("decision_abc")
        assert not is_memory_id("explanation_abc")
        assert not is_memory_id("")

    def test_rejects_none(self) -> None:
        assert not is_memory_id(None)


class TestCanonicalMemoryId:
    def test_deterministic(self) -> None:
        assert canonical_memory_id(MemoryScope.GLOBAL) == canonical_memory_id(
            MemoryScope.GLOBAL
        )

    def test_different_scopes_differ(self) -> None:
        assert canonical_memory_id(MemoryScope.GLOBAL) != canonical_memory_id(
            MemoryScope.PROJECT
        )

    def test_prefix(self) -> None:
        assert canonical_memory_id(MemoryScope.ENGINE).startswith(MEMORY_PREFIX)

    def test_rejects_invalid_scope(self) -> None:
        with pytest.raises(MemoryIdentityError, match="invalid"):
            canonical_memory_id("bogus")  # type: ignore[arg-type]


class TestMemoryIdentity:
    def test_bundle_fields(self) -> None:
        identity = memory_identity(MemoryScope.PROJECT)
        assert identity.scope == MemoryScope.PROJECT
        assert identity.memory_id == canonical_memory_id(MemoryScope.PROJECT)

    def test_reproducible(self) -> None:
        assert memory_identity(MemoryScope.ENGINE) == memory_identity(MemoryScope.ENGINE)
