"""Capability-domain exception hierarchy.

Every exception chains to :class:`CapabilityError` so callers can catch the
whole domain with one ``except CapabilityError``.
"""

from __future__ import annotations


class CapabilityError(Exception):
    """Base exception for all capability-domain errors."""


class CapabilityValidationError(CapabilityError):
    """Raised when a capability object violated an engine invariant."""


class CapabilityIdentityError(CapabilityError):
    """Raised when a deterministic capability identity cannot be computed."""


class CapabilityCompositionError(CapabilityError):
    """Raised when composition of capability components fails."""


class CapabilityNotFoundError(CapabilityError):
    """Raised when a capability dependency is not found."""
