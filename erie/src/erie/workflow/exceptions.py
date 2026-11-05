"""Workflow-domain exception hierarchy.

Every exception chains to :class:`WorkflowError` so callers can catch the
whole domain with one ``except WorkflowError``.
"""

from __future__ import annotations


class WorkflowError(Exception):
    """Base exception for all workflow-domain errors."""


class WorkflowValidationError(WorkflowError):
    """Raised when a workflow object violated an engine invariant."""


class WorkflowIdentityError(WorkflowError):
    """Raised when a deterministic workflow identity cannot be computed."""


class WorkflowCompositionError(WorkflowError):
    """Raised when composition of workflow components fails."""


class WorkflowStateError(WorkflowError):
    """Raised when a workflow phase transition is invalid."""


class WorkflowNotFoundError(WorkflowError):
    """Raised when a workflow is not found."""
