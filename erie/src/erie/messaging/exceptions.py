"""Messaging-domain exception hierarchy.

Every exception chains to :class:`MessagingError` so callers can catch the
whole domain with one ``except MessagingError``.
"""

from __future__ import annotations


class MessagingError(Exception):
    """Base exception for all messaging-domain errors."""


class MessagingValidationError(MessagingError):
    """Raised when a messaging object violated a runtime invariant."""


class MessagingIdentityError(MessagingError):
    """Raised when a deterministic messaging identity cannot be computed."""


class MessagingCompositionError(MessagingError):
    """Raised when composition of messaging components fails."""


class MessagingNotFoundError(MessagingError):
    """Raised when a messaging object is not found."""
