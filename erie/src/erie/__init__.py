"""ERIE — Epistemic Reasoning & Investigation Engine.

ERIE is an engine consumed by applications. Applications define domains;
ERIE provides retrieval and evidence-grounded intelligence. This package
exposes the public contracts that applications and MCP servers share.

Layering:

- ``erie.api`` — public contracts. The stable surface.
- ``erie.core`` — orchestration only. Depends on contracts.
- ``erie.retrieval``, ``erie.evidence``, ``erie.intelligence`` — subsystem
  implementations (future work) behind the contracts in ``erie.api``.
- ``erie.adapters`` — every external dependency lives here. Vendor names and
  SDKs never appear outside this package.
- ``erie.mcp`` — native MCP implementation: the active runtime, built on
  the official MCP SDK (``erie[mcp]`` extra). The ``MCPTransport`` /
  ``MCPServer`` / ``MCPClient`` names re-exported here are deprecated
  legacy contracts retained for import compatibility only.
- ``erie.config`` — configuration abstractions.
- ``erie.shared`` — truly generic utilities only. Must never become a
  dumping ground.
"""

from erie.api import (
    BlobStore,
    DocumentStore,
    EmbeddingAdapter,
    Evidence,
    EvidenceReference,
    EvidenceSet,
    EvidenceStore,
    InferenceRequest,
    InferenceResult,
    MCPClient,
    MCPServer,
    MCPTransport,
    ModelAdapter,
    ReasoningEngine,
    RetrievalRequest,
    RetrievalResult,
    Retriever,
    StorageAdapter,
    TokenizerAdapter,
)

__all__ = [
    "BlobStore",
    "DocumentStore",
    "EmbeddingAdapter",
    "Evidence",
    "EvidenceReference",
    "EvidenceSet",
    "EvidenceStore",
    "InferenceRequest",
    "InferenceResult",
    "MCPClient",
    "MCPServer",
    "MCPTransport",
    "ModelAdapter",
    "ReasoningEngine",
    "Retriever",
    "RetrievalRequest",
    "RetrievalResult",
    "StorageAdapter",
    "TokenizerAdapter",
]
