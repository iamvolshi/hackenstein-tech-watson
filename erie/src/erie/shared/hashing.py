"""Deterministic digest primitives shared by ERIE identity derivation.

Every ERIE identity is derived from stable semantic inputs via SHA-256:

  <prefix> + sha256(payload)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness
participate in identity. Results are reproducible from identical inputs.
These two helpers are the single engine-wide implementation of that
primitive; each domain identity module composes them with its own prefix,
payload, and normalization rules.
"""

from __future__ import annotations

import hashlib

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "SEPARATOR",
    "_sha256_hex",
    "_truncate",
]

IDENTITY_HASH_LENGTH = 16
SEPARATOR = "|"


def _sha256_hex(data: str) -> str:
    """Full lowercase hex SHA-256 digest of ``data`` (UTF-8 encoded)."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _truncate(digest: str, length: int = IDENTITY_HASH_LENGTH) -> str:
    """Truncate a hex digest to ``length`` characters."""
    return digest[:length]
