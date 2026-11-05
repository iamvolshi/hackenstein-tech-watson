"""Context-domain exception hierarchy.

Every exception chains to :class:`ContextError` so callers can catch the whole
domain with one ``except ContextError``.
"""

from __future__ import annotations


class ContextError(Exception):
    """Base exception for all context-domain errors."""


class ContextValidationError(ContextError):
    """Raised when a context object violated an engine invariant."""


class ContextIdentityError(ContextError):
    """Raised when a deterministic context identity cannot be computed."""


class ContextCompositionError(ContextError):
    """Raised when composition of context items fails."""


class ContextNotFoundError(ContextError):
    """Raised when a context item is not found."""
