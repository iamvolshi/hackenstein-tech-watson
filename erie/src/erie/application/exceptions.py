"""ERIE application exceptions.

Every exception chains to :class:`ExecutionPersistenceError` so callers can
catch the whole execution-persistence boundary with one ``except`` clause.
"""

from __future__ import annotations


class ExecutionPersistenceError(Exception):
    """Raised when an execution record cannot be saved or loaded faithfully."""


class ExecutionConflictError(ExecutionPersistenceError):
    """Raised when saving an execution under an id already held by different
    content — a repository never silently overwrites history."""
