"""ERIE Docket exceptions."""

from __future__ import annotations


class DocketError(Exception):
    """Base exception for all ERIE Docket errors."""


class DocketIdentityError(DocketError):
    """Raised when a deterministic Docket identity cannot be computed."""


class DocketCompositionError(DocketError):
    """Raised when a Docket cannot be composed from a compilation selection."""


class DocketRepositoryError(DocketError):
    """Raised when the Docket repository cannot store or load a Docket."""


class DocketConflictError(DocketRepositoryError):
    """Raised when saving a Docket under an id already held by different content."""


class DocketTraversalError(DocketError):
    """Raised when a Docket custody chain cannot be traversed."""


class DocketNotFoundError(DocketTraversalError):
    """Raised when the requested root Docket is absent from the repository."""


class DocketLineageCycleError(DocketTraversalError):
    """Raised when Docket parent lineage contains a cycle."""


class DocketValidationError(DocketError):
    """Raised when a Docket or its custody chain fails structural validation."""