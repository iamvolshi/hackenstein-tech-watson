"""In-memory reference storage adapters.

Canonical, first-party implementations of the public storage contracts
(:class:`~erie.api.evidence.EvidenceStore`, :class:`~erie.api.storage.DocumentStore`,
:class:`~erie.api.storage.BlobStore`). Applications never instantiate these
classes directly — they obtain them through the Platform surface via
:func:`register_memory_storage`.
"""

from __future__ import annotations

from erie.adapters.memory.blob_store import MemoryBlobStore
from erie.adapters.memory.document_store import MemoryDocumentStore
from erie.adapters.memory.evidence_store import MemoryEvidenceStore
from erie.api.evidence import EvidenceStore
from erie.api.storage import BlobStore, DocumentStore
from erie.core.registry import ComponentRegistry

__all__ = [
    "MemoryEvidenceStore",
    "MemoryDocumentStore",
    "MemoryBlobStore",
    "register_memory_storage",
]


def register_memory_storage(container: ComponentRegistry) -> None:
    """Bind the reference in-memory storage adapters to their contracts.

    Resolve :class:`EvidenceStore`, :class:`DocumentStore`, and
    :class:`BlobStore` from ``container`` after registration to obtain
    working implementations without implementing the contracts yourself.
    """
    container.register(EvidenceStore, MemoryEvidenceStore())
    container.register(DocumentStore, MemoryDocumentStore())
    container.register(BlobStore, MemoryBlobStore())
