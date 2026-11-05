"""Relationship-domain exception hierarchy.

Every exception chains to :class:`RelationshipError` so callers can catch the
whole domain with one ``except RelationshipError``.
"""

from __future__ import annotations


class RelationshipError(Exception):
    """Base exception for all relationship-domain errors."""


class InvalidEndpointError(RelationshipError):
    """Raised when an endpoint reference is missing or malformed."""


class InvalidRelationshipError(RelationshipError):
    """Raised when a relationship is structurally invalid."""


class RelationshipIdentityError(RelationshipError):
    """Raised when a relationship identity cannot be computed or is inconsistent."""


class RelationshipValidationError(RelationshipError):
    """Raised when a relationship fails engine-invariant validation."""


class RelationshipConflictError(RelationshipError):
    """Raised when a write conflicts with an existing relationship (unexpected)."""


class RelationshipNotFoundError(RelationshipError):
    """Raised when a relationship or canonical relationship is not found."""


class CanonicalizationError(RelationshipError):
    """Raised when canonicalization of a relationship fails."""


class CanonicalConflictError(RelationshipError):
    """Raised when a canonical relationship write conflicts."""


class ProvenanceError(RelationshipError):
    """Raised when relationship provenance is invalid."""
