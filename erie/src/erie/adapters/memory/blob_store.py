"""In-memory reference implementation of :class:`~erie.api.storage.BlobStore`.

Canonical, first-party reference adapter for the public binary blob storage
contract. Deterministic and externally immutable: blobs are keyed by string;
``put`` overwrites by key; ``get`` raises ``KeyError`` for unknown keys.
No persistence, no threading guarantees, no side effects beyond repository
state.
"""

from __future__ import annotations

from erie.api.storage import BlobStore


class MemoryBlobStore(BlobStore):
    """In-memory :class:`BlobStore` keyed by blob key."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}
        self._connected = False

    def connect(self) -> None:
        """Open the connection to the storage backend (no-op, idempotent)."""
        self._connected = True

    def disconnect(self) -> None:
        """Close the connection to the storage backend (no-op, idempotent)."""
        self._connected = False

    def put(self, key: str, blob: bytes) -> None:
        """Store a blob under a key, overwriting any prior value."""
        self._blobs[key] = blob

    def get(self, key: str) -> bytes:
        """Retrieve a blob by key.

        Raises ``KeyError`` when no blob exists for the key.
        """
        return self._blobs[key]


__all__ = ["MemoryBlobStore"]
