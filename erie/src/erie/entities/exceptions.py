"""Entity-domain exceptions.

ERIE engine exceptions for entity-domain failures (validation, identity,
canonicalization, merging). They derive from a single ``EntityError`` root so
engine callers can catch entity failures distinctly from claim/evidence failures.

No infrastructure or storage exceptions live here — those are adapter concerns.
"""

from __future__ import annotations


class EntityError(Exception):
    """Base for all entity-domain engine errors."""


class EntityValidationError(EntityError):
    """An entity record violated an engine invariant."""


class CanonicalizationError(EntityError):
    """Canonicalization of an entity failed."""


class EntityIdentityError(EntityError):
    """A deterministic identity could not be computed for an entity."""


class EntityMergeError(EntityError):
    """Merging entities failed due to conflicting data."""


class AliasConflictError(EntityError):
    """An alias conflicts with an existing canonical identity."""
