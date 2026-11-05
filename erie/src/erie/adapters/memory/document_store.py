"""In-memory reference implementation of :class:`~erie.api.storage.DocumentStore`.

Canonical, first-party reference adapter for the public document storage
contract. Deterministic and externally immutable: documents are keyed by
string; ``put`` overwrites by key; ``get`` raises ``KeyError`` for unknown
keys. No persistence, no threading guarantees, no side effects beyond
repository state.
"""

from __future__ import annotations

from erie.api.storage import DocumentStore


class MemoryDocumentStore(DocumentStore):
    """In-memory :class:`DocumentStore` keyed by document key."""

    def __init__(self) -> None:
        self._documents: dict[str, str] = {}
        self._connected = False

    def connect(self) -> None:
        """Open the connection to the storage backend (no-op, idempotent)."""
        self._connected = True

    def disconnect(self) -> None:
        """Close the connection to the storage backend (no-op, idempotent)."""
        self._connected = False

    def put(self, key: str, document: str) -> None:
        """Store a document under a key, overwriting any prior value."""
        self._documents[key] = document

    def get(self, key: str) -> str:
        """Retrieve a document by key.

        Raises ``KeyError`` when no document exists for the key.
        """
        return self._documents[key]


__all__ = ["MemoryDocumentStore"]
