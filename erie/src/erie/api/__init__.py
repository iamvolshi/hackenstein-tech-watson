"""Public contracts — the stable surface of ERIE.

Consumers — applications, MCP clients, other AI systems — interact with the
engine only through these contracts. Engine code depends on these contracts
and never on concrete implementations. Adapters implement them.

The MCP ABCs re-exported here (``MCPTransport``, ``MCPServer``,
``MCPClient``) are legacy vendor-neutral contracts, deprecated and retained
only so existing imports keep resolving. They no longer describe ERIE's
active MCP runtime, which is built on the official MCP SDK through
``erie.mcp``. See :mod:`erie.api.mcp`.

No vendor name appears in this package.
"""

from erie.api.evidence import (
    Evidence,
    EvidenceReference,
    EvidenceSet,
    EvidenceStore,
)
from erie.api.intelligence import (
    InferenceRequest,
    InferenceResult,
    ReasoningEngine,
)
from erie.api.mcp import MCPClient, MCPServer, MCPTransport
from erie.api.models import (
    EmbeddingAdapter,
    ModelAdapter,
    TokenizerAdapter,
)
from erie.api.retrieval import RetrievalRequest, RetrievalResult, Retriever
from erie.api.storage import BlobStore, DocumentStore, StorageAdapter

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
