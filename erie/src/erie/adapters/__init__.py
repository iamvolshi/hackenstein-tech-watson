"""Adapter boundary.

Every external dependency lives behind an adapter: model providers, embedding
providers, vector stores, graph databases, SQL databases, storage, MCP
transports, authentication, and configuration sources.

Vendor names and SDK imports belong only inside this package. No vendor name
may ever appear in engine code.

Reference adapters:

- :mod:`erie.adapters.memory` — canonical in-memory implementations of the
  public storage contracts (``EvidenceStore``, ``DocumentStore``,
  ``BlobStore``), obtained through :func:`register_memory_storage`.
- :mod:`erie.adapters.file` — a durable file-backed ``EvidenceStore``,
  obtained through :func:`register_file_storage`.
- :mod:`erie.adapters.retrieval` — a concrete ``Retriever`` backed by an
  ``EvidenceStore``, obtained through :func:`register_retriever`.
- :mod:`erie.adapters.intelligence` — a concrete ``ReasoningEngine`` grounded
  in the supplied ``EvidenceSet``, obtained through
  :func:`register_reasoning_engine`.
"""

from __future__ import annotations

from erie.adapters.file import (
    EvidenceStoreError,
    FileEvidenceStore,
    register_file_storage,
)
from erie.adapters.intelligence import (
    EvidenceGroundedReasoningEngine,
    register_reasoning_engine,
)
from erie.adapters.memory import (
    MemoryBlobStore,
    MemoryDocumentStore,
    MemoryEvidenceStore,
    register_memory_storage,
)
from erie.adapters.retrieval import (
    EvidenceStoreRetriever,
    register_retriever,
)

__all__ = [
    "MemoryEvidenceStore",
    "MemoryDocumentStore",
    "MemoryBlobStore",
    "FileEvidenceStore",
    "EvidenceStoreError",
    "EvidenceStoreRetriever",
    "EvidenceGroundedReasoningEngine",
    "register_memory_storage",
    "register_file_storage",
    "register_retriever",
    "register_reasoning_engine",
]
