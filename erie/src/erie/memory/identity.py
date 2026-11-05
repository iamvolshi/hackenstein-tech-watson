"""Deterministic memory identity.

ERIE-authoritative identity strategy — the memory_id is derived from the scope
+ schema version, not from execution state.

  memory_id = "memory_" + sha256(scope + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.memory.exceptions import MemoryIdentityError
from erie.memory.models import MemoryIdentity, MemoryScope
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "MEMORY_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_memory_id",
    "memory_identity",
    "is_memory_id",
    "MemoryIdentity",
    "MemoryScope",
]

IDENTITY_HASH_LENGTH = 16
MEMORY_PREFIX = "memory_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_memory_id(mid: str | None) -> bool:
    """True if ``mid`` looks like a memory id (``memory_`` prefix)."""
    return bool(mid) and isinstance(mid, str) and mid.startswith(MEMORY_PREFIX)


def canonical_memory_id(
    scope: MemoryScope,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic memory id from scope + schema version."""
    if not isinstance(scope, MemoryScope):
        raise MemoryIdentityError(
            f"Memory scope is invalid for memory_id derivation: {scope!r}."
        )
    payload = f"{scope.value}{SEPARATOR}{schema_version}"
    return f"{MEMORY_PREFIX}{_truncate(_sha256_hex(payload))}"


def memory_identity(
    scope: MemoryScope,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> MemoryIdentity:
    """Compute the deterministic identity bundle for a memory."""
    return MemoryIdentity(
        memory_id=canonical_memory_id(scope, schema_version=schema_version),
        scope=scope,
    )
