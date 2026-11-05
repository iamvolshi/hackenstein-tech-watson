"""Policy-domain exception hierarchy.

Every exception chains to :class:`PolicyError` so callers can catch the
whole domain with one ``except PolicyError``.
"""

from __future__ import annotations


class PolicyError(Exception):
    """Base exception for all policy-domain errors."""


class PolicyValidationError(PolicyError):
    """Raised when a policy or policy result violated an engine invariant."""


class PolicyIdentityError(PolicyError):
    """Raised when a deterministic policy identity cannot be computed."""


class PolicyEvaluationError(PolicyError):
    """Raised when evaluation of a policy against a target fails."""


class PolicyCompositionError(PolicyError):
    """Raised when composition of policies fails."""


class PolicyThresholdError(PolicyError):
    """Raised when a policy threshold is invalid or misapplied."""


class PolicyNotFoundError(PolicyError):
    """Raised when a policy is not found."""