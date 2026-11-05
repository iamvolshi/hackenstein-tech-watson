"""ERIE Context Domain.

The Context Domain answers one question:

  "What information is currently in scope for engine evaluation?"

Context is the engine's semantic working set. It is not chat history, prompt
context, retrieval context, browser context, or UI state. Context is transient;
Memory is persistent. A Context contains references only — never copies.

Context references the engine domains (investigation, memory, evidence, claims,
entities, relationships, reasoning, assessment, workflow, strategy, decision,
explanation) but owns none of them. Scopes and windows are semantic — they
never filter or retrieve data.

Identity is deterministic: context_id = "context_" + sha256(investigation_id +
"|" + window + "|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime
state, no storage ids.

Context defines semantic scope only. It introduces no retrieval, vector search,
embeddings, prompt assembly, LLM context, browser state, UI, storage, HTTP, or
orchestration. Applications determine how to populate it.

Architecture:
  - ``erie.context`` (this package) — engine domain implementation:
    immutable context models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.context.contracts import (
    ContextEngine,
    ContextIdentityProvider,
    ContextRepository,
    ContextValidator,
    canonical_context_id,
    create_context_for_investigation,
    get_context,
    is_context_id,
    upsert_context,
)
from erie.context.exceptions import (
    ContextCompositionError,
    ContextError,
    ContextIdentityError,
    ContextNotFoundError,
    ContextValidationError,
)
from erie.context.identity import (
    CONTEXT_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    ContextIdentity,
    context_identity,
    normalize_investigation_id,
)
from erie.context.lifecycle import (
    add_item,
    change_scope,
    change_window,
    create_context,
    create_identity,
    derive_summary,
    remove_item,
    validate,
)
from erie.context.models import (
    Context,
    ContextItem,
    ContextItemKind,
    ContextScope,
    ContextSummary,
    ContextWindow,
    ContextWindowKind,
)
from erie.context.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_context,
    validate_context_identity,
    validate_context_item,
    validate_context_summary,
    validate_context_window,
)

__all__ = [
    # Identity
    "CONTEXT_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "ContextIdentity",
    "canonical_context_id",
    "context_identity",
    "normalize_investigation_id",
    "is_context_id",
    # Models
    "Context",
    "ContextScope",
    "ContextWindow",
    "ContextWindowKind",
    "ContextItem",
    "ContextItemKind",
    "ContextSummary",
    # Lifecycle
    "create_context",
    "create_identity",
    "add_item",
    "remove_item",
    "change_window",
    "change_scope",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_context",
    "validate_context_identity",
    "validate_context_item",
    "validate_context_window",
    "validate_context_summary",
    "compute_summary",
    # Contracts
    "ContextEngine",
    "ContextRepository",
    "ContextValidator",
    "ContextIdentityProvider",
    "create_context_for_investigation",
    "get_context",
    "upsert_context",
    # Exceptions
    "ContextError",
    "ContextValidationError",
    "ContextIdentityError",
    "ContextCompositionError",
    "ContextNotFoundError",
]
