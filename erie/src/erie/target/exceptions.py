"""Target-centered cognition exceptions."""

from __future__ import annotations


class TargetError(Exception):
    """Base exception for all target-centered cognition errors."""


class TargetIdentityError(TargetError):
    """Raised when a deterministic target identity cannot be computed."""


class TargetCompositionError(TargetError):
    """Raised when a target, workspace, or seed cannot be composed."""
