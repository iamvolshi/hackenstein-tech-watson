"""Runtime-domain contracts.

Defines interfaces only — what the Runtime requires of any storage/state
backend. No implementations.

The Runtime composes the frozen ERIE Engine v1.0. It coordinates engine
execution; it never changes engine meaning and never performs work itself.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.runtime.models import (
    Runtime,
    RuntimeIdentity,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)

__all__ = [
    "RuntimeEngine",
    "RuntimeRepository",
    "RuntimeValidator",
    "RuntimeIdentityProvider",
    "create_runtime_for_session",
    "get_runtime",
    "upsert_runtime",
    "is_runtime_id",
    "canonical_runtime_id",
    "RuntimeIdentity",
]


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith("runtime_")


def canonical_runtime_id(
    session_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.runtime.identity import canonical_runtime_id as _cid

    return _cid(session_id, schema_version=schema_version)


def create_runtime_for_session(
    engine: "RuntimeEngine",
    session_id: str,
) -> Runtime:
    """Create a deterministic runtime for a session."""
    return engine.create_runtime(session_id)


def get_runtime(repo: "RuntimeRepository", runtime_id: str) -> Runtime | None:
    """Fetch a runtime by its deterministic ``runtime_`` id."""
    if not is_runtime_id(runtime_id):
        from erie.runtime.exceptions import RuntimeIdentityError

        raise RuntimeIdentityError(
            f"{runtime_id!r} is not a valid canonical runtime id."
        )
    return repo.get_runtime(runtime_id)


def upsert_runtime(repo: "RuntimeRepository", runtime: Runtime) -> Runtime:
    """Upsert a runtime (idempotent by deterministic canonical id)."""
    return repo.upsert_runtime(runtime)


@runtime_checkable
class RuntimeEngine(Protocol):
    """State backend contract for the ERIE runtime layer.

    Implementations must be deterministic: identical inputs must produce
    identical Runtimes (same runtime_id and derived summary).
    """

    @abstractmethod
    def create_runtime(self, session_id: str) -> Runtime:
        """Create a deterministic runtime for a session."""

    @abstractmethod
    def attach_session(self, runtime: Runtime, session_reference: str) -> Runtime:
        """Return a new runtime with its session reference set."""

    @abstractmethod
    def change_state(self, runtime: Runtime, state: RuntimeState) -> Runtime:
        """Return a new runtime advanced to a state."""

    @abstractmethod
    def create_snapshot(self, runtime: Runtime) -> Runtime:
        """Return a new runtime with an immutable snapshot captured."""

    @abstractmethod
    def derive_summary(self, runtime: Runtime) -> RuntimeSummary:
        """Derive the immutable runtime summary."""


@runtime_checkable
class RuntimeRepository(Protocol):
    """Storage contract the Runtime requires of any backend.

    All reads are by deterministic runtime id.
    """

    @abstractmethod
    def get_runtime(self, runtime_id: str) -> Runtime | None:
        """Return the runtime with ``runtime_`` id, or None."""

    @abstractmethod
    def upsert_runtime(self, runtime: Runtime) -> Runtime:
        """Insert or replace ``runtime`` (idempotent by runtime id)."""

    @abstractmethod
    def get_runtime_by_session(self, session_id: str) -> Runtime | None:
        """Return the runtime for a session id, or None."""


@runtime_checkable
class RuntimeValidator(Protocol):
    """Validation contract for runtime objects."""

    @abstractmethod
    def validate_runtime(self, runtime: Runtime) -> bool:
        """Return True if the runtime passes validation."""

    @abstractmethod
    def validate_snapshot(self, snapshot: RuntimeSnapshot) -> bool:
        """Return True if the snapshot is valid."""


@runtime_checkable
class RuntimeIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for runtimes."""

    @abstractmethod
    def canonical_runtime_id(
        self, session_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic runtime id from session id."""
