"""Attention Engine exceptions.

Every exception chains to :class:`AttentionError` so callers can catch the
whole domain with one ``except AttentionError``.
"""

from __future__ import annotations


class AttentionError(Exception):
    """Base exception for all attention-engine errors."""


class AttentionIdentityError(AttentionError):
    """Raised when a deterministic attention identity cannot be computed."""


class AttentionCompositionError(AttentionError):
    """Raised when an attention context or decision cannot be composed."""
