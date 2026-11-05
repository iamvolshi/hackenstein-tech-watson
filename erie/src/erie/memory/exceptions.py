"""Memory-domain exception hierarchy.

Every exception chains to :class:`MemoryError` so callers can catch the whole
domain with one ``except MemoryError``.
"""

from __future__ import annotations


class MemoryError(Exception):
    """Base exception for all memory-domain errors."""


class MemoryValidationError(MemoryError):
    """Raised when a memory object violated an engine invariant."""


class MemoryIdentityError(MemoryError):
    """Raised when a deterministic memory identity cannot be computed."""


class MemoryCompositionError(MemoryError):
    """Raised when composition of memory entries fails."""


class MemoryNotFoundError(MemoryError):
    """Raised when a memory entry is not found."""
