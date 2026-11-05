"""Evidence-specific exceptions.

ERIE engine exceptions for evidence-domain failures (validation, identity,
canonicalization). They derive from a single ``EvidenceError`` root so engine
callers can catch evidence failures distinctly from claim/knowledge failures.

No infrastructure or storage exceptions live here — those are adapter concerns.
"""

from __future__ import annotations


class EvidenceError(Exception):
    """Base for all evidence-domain engine errors."""


class EvidenceValidationError(EvidenceError):
    """An evidence record violated an engine invariant."""


class InvalidArtifactError(EvidenceError):
    """An artifact could not be constructed or verified."""


class CanonicalizationError(EvidenceError):
    """Canonicalization of an artifact failed."""


class EvidenceIdentityError(EvidenceError):
    """A deterministic identity could not be computed for evidence."""
