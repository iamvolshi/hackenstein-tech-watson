"""Execution-domain exception hierarchy.

Every exception chains to :class:`ExecutionError` so callers can catch the
whole domain with one ``except ExecutionError``.
"""

from __future__ import annotations


class ExecutionError(Exception):
    """Base exception for all execution-domain errors."""


class ExecutionValidationError(ExecutionError):
    """Raised when an execution object violated an engine invariant."""


class ExecutionIdentityError(ExecutionError):
    """Raised when a deterministic execution identity cannot be computed."""


class ExecutionCompositionError(ExecutionError):
    """Raised when composition of execution objects fails."""


class ExecutionStateError(ExecutionError):
    """Raised when an execution state transition is invalid."""


class ExecutionNotFoundError(ExecutionError):
    """Raised when an execution is not found."""
