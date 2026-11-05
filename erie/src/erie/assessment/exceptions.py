"""Assessment-domain exception hierarchy.

Every exception chains to :class:`AssessmentError` so callers can catch the
whole domain with one ``except AssessmentError``.
"""

from __future__ import annotations


class AssessmentError(Exception):
    """Base exception for all assessment-domain errors."""


class AssessmentValidationError(AssessmentError):
    """Raised when an assessment object violated an engine invariant."""


class AssessmentIdentityError(AssessmentError):
    """Raised when a deterministic assessment identity cannot be computed."""


class AssessmentEvaluationError(AssessmentError):
    """Raised when assessment of an investigation fails."""


class AssessmentCompositionError(AssessmentError):
    """Raised when composition of assessment objects fails."""


class AssessmentScoreError(AssessmentError):
    """Raised when an assessment score is invalid or misapplied."""


class AssessmentNotFoundError(AssessmentError):
    """Raised when an assessment is not found."""
