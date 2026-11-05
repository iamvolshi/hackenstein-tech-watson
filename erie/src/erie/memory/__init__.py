"""ERIE Memory Domain.

The Memory Domain answers one question:

  "What should the engine remember?"

Memory is an engine concept — it is not storage, not a database, and not
retrieval. It represents persistent semantic knowledge across engine
lifecycles. A Memory is an immutable collection of retained engine knowledge,
holding references only — never copies.

Memory references the engine domains (investigation, decision, explanation,
canon, entity, claim, evidence, relationship, workflow, strategy) but owns none
of them. Retention and scope are semantic meanings — they never delete or
store data.

Identity is deterministic: memory_id = "memory_" + sha256(scope + "|" +
schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no storage
ids.

Memory introduces no databases, Firestore, SQLite, retrieval, indexing,
embeddings, vector search, LLM memory, HTTP, Cloud Functions, or UI.
Applications decide how to store it.

Architecture:
  - ``erie.memory`` (this package) — engine domain implementation:
    immutable memory models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.memory.contracts import (
    MemoryEngine,
    MemoryIdentityProvider,
    MemoryRepository,
    MemoryValidator,
    canonical_memory_id,
    create_memory_for_scope,
    get_memory,
    is_memory_id,
    upsert_memory,
)
from erie.memory.exceptions import (
    MemoryCompositionError,
    MemoryError,
    MemoryIdentityError,
    MemoryNotFoundError,
    MemoryValidationError,
)
from erie.memory.identity import (
    IDENTITY_HASH_LENGTH,
    MEMORY_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    MemoryIdentity,
    memory_identity,
)
from erie.memory.lifecycle import (
    add_entry,
    archive_entry,
    change_retention,
    create_identity,
    create_memory,
    derive_summary,
    validate,
)
from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryEntryKind,
    MemoryReference,
    MemoryReferenceKind,
    MemoryRetention,
    MemoryScope,
    MemorySummary,
)
from erie.memory.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_memory,
    validate_memory_entry,
    validate_memory_identity,
    validate_memory_reference,
    validate_memory_summary,
)

__all__ = [
    # Identity
    "MEMORY_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "MemoryIdentity",
    "canonical_memory_id",
    "memory_identity",
    "is_memory_id",
    # Models
    "Memory",
    "MemoryScope",
    "MemoryRetention",
    "MemoryEntry",
    "MemoryEntryKind",
    "MemoryReference",
    "MemoryReferenceKind",
    "MemorySummary",
    # Lifecycle
    "create_memory",
    "create_identity",
    "add_entry",
    "archive_entry",
    "change_retention",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_memory",
    "validate_memory_identity",
    "validate_memory_entry",
    "validate_memory_reference",
    "validate_memory_summary",
    "compute_summary",
    # Contracts
    "MemoryEngine",
    "MemoryRepository",
    "MemoryValidator",
    "MemoryIdentityProvider",
    "create_memory_for_scope",
    "get_memory",
    "upsert_memory",
    # Exceptions
    "MemoryError",
    "MemoryValidationError",
    "MemoryIdentityError",
    "MemoryCompositionError",
    "MemoryNotFoundError",
]
