"""Runtime-domain exception hierarchy.

Every exception chains to :class:`RuntimeError` so callers can catch the whole
domain with one ``except RuntimeError``.
"""

from __future__ import annotations


class RuntimeError(Exception):
    """Base exception for all runtime-domain errors."""


class RuntimeValidationError(RuntimeError):
    """Raised when a runtime object violated an engine invariant."""


class RuntimeIdentityError(RuntimeError):
    """Raised when a deterministic runtime identity cannot be computed."""


class RuntimeCompositionError(RuntimeError):
    """Raised when composition of runtime references fails."""


class RuntimeStateError(RuntimeError):
    """Raised when a runtime state transition is invalid."""


class RuntimeNotFoundError(RuntimeError):
    """Raised when a runtime component is not found."""
