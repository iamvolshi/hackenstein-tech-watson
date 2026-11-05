"""Storage contracts.

All persistence — documents, blobs, indexes, provenance logs — sits behind
these contracts. Concrete backends (databases, object stores, vector stores)
are adapters; the engine never knows a backend by name.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class StorageAdapter(ABC):
    """Base contract for all storage backends.

    Lifecycle operations shared by every store. Capability-specific contracts
    (``DocumentStore``, ``BlobStore``, and index stores) build on this.
    """

    @abstractmethod
    def connect(self) -> None:
        """Open the connection to the storage backend."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close the connection to the storage backend."""


class DocumentStore(StorageAdapter):
    """Contract for document persistence."""

    @abstractmethod
    def put(self, key: str, document: str) -> None:
        """Store a document under a key."""

    @abstractmethod
    def get(self, key: str) -> str:
        """Retrieve a document by key."""


class BlobStore(StorageAdapter):
    """Contract for binary blob persistence."""

    @abstractmethod
    def put(self, key: str, blob: bytes) -> None:
        """Store a blob under a key."""

    @abstractmethod
    def get(self, key: str) -> bytes:
        """Retrieve a blob by key."""
