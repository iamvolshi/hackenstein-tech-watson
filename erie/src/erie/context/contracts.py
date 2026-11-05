"""Context-domain contracts.

Defines engine interfaces only — what the Context engine requires of any
storage/state backend. No implementations.

The Context engine defines the semantic working set for engine evaluation.
Applications determine how to populate it; the engine never retrieves.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.context.models import (
    Context,
    ContextIdentity,
    ContextItem,
    ContextScope,
    ContextSummary,
    ContextWindowKind,
)

__all__ = [
    "ContextEngine",
    "ContextRepository",
    "ContextValidator",
    "ContextIdentityProvider",
    "create_context_for_investigation",
    "get_context",
    "upsert_context",
    "is_context_id",
    "canonical_context_id",
    "ContextIdentity",
]


def is_context_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a context id (``context_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("context_")


def canonical_context_id(
    investigation_id: str,
    window_kind: ContextWindowKind,
    *,
    schema_version: int = 1,
) -> str:
    from erie.context.identity import canonical_context_id as _cid

    return _cid(investigation_id, window_kind, schema_version=schema_version)


def create_context_for_investigation(
    engine: "ContextEngine",
    investigation_id: str,
) -> Context:
    """Create a deterministic context for an investigation."""
    return engine.create_context(investigation_id)


def get_context(repo: "ContextRepository", context_id: str) -> Context | None:
    """Fetch a context by its deterministic ``context_`` id."""
    if not is_context_id(context_id):
        from erie.context.exceptions import ContextIdentityError

        raise ContextIdentityError(f"{context_id!r} is not a valid canonical context id.")
    return repo.get_context(context_id)


def upsert_context(repo: "ContextRepository", context: Context) -> Context:
    """Upsert a context (idempotent by deterministic canonical id)."""
    return repo.upsert_context(context)


@runtime_checkable
class ContextEngine(Protocol):
    """State backend contract for the ERIE context layer.

    Implementations must be deterministic: identical inputs must produce
    identical Contexts (same context_id and derived summary).
    """

    @abstractmethod
    def create_context(self, investigation_id: str) -> Context:
        """Create a deterministic context for an investigation."""

    @abstractmethod
    def add_item(self, context: Context, item: ContextItem) -> Context:
        """Return a new context with an item added (immutable)."""

    @abstractmethod
    def remove_item(self, context: Context, item_id: str) -> Context:
        """Return a new context with an item removed."""

    @abstractmethod
    def change_window(
        self, context: Context, window_kind: ContextWindowKind
    ) -> Context:
        """Return a new context with a different active window."""

    @abstractmethod
    def change_scope(self, context: Context, scope: ContextScope) -> Context:
        """Return a new context with a different semantic scope."""

    @abstractmethod
    def derive_summary(self, context: Context) -> ContextSummary:
        """Derive the immutable context summary."""


@runtime_checkable
class ContextRepository(Protocol):
    """Storage contract the Context engine requires of any backend.

    All reads are by deterministic context id.
    """

    @abstractmethod
    def get_context(self, context_id: str) -> Context | None:
        """Return the context with ``context_`` id, or None."""

    @abstractmethod
    def upsert_context(self, context: Context) -> Context:
        """Insert or replace ``context`` (idempotent by context id)."""

    @abstractmethod
    def get_context_by_investigation_window(
        self, investigation_id: str, window_kind: ContextWindowKind
    ) -> Context | None:
        """Return the context for an investigation and window, or None."""


@runtime_checkable
class ContextValidator(Protocol):
    """Validation contract for context objects."""

    @abstractmethod
    def validate_context(self, context: Context) -> bool:
        """Return True if the context passes engine validation."""

    @abstractmethod
    def validate_item(self, item: ContextItem) -> bool:
        """Return True if the item is valid."""


@runtime_checkable
class ContextIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for contexts."""

    @abstractmethod
    def canonical_context_id(
        self,
        investigation_id: str,
        window_kind: ContextWindowKind,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic context id from investigation + window."""
