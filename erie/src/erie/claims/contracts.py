"""Claim System contracts (ports).

Abstract interfaces only — no persistence, no adapters (OCME-008 §Contracts).
Concrete implementations live behind these in applications/adapters.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.claims.models import (
    CanonicalClaim,
    Claim,
    ClaimProvenance,
    ClaimRevision,
    ClaimStatus,
    ConfidenceFactors,
    RelationshipType,
)
from erie.claims.revisions import ClaimRevisionHistory
from erie.claims.revisions import ClaimRevisionHistory as _History  # noqa: F401
from erie.claims.transitions import TransitionResult


class ClaimIdentityProvider(ABC):
    """Produces the deterministic, content-addressed claim id."""

    @abstractmethod
    def claim_id(self, statement: str | None) -> str:
        """Return the deterministic id for ``statement``."""


class ClaimValidator(ABC):
    """Validates engine-semantic invariants of claims and relationships."""

    @abstractmethod
    def validate_claim(self, claim: Claim) -> "tuple[object, ...]":
        """Return a validation result (valid, issues)."""


class ClaimLifecycle(ABC):
    """Manages claim status transitions and confidence↔status derivation."""

    @abstractmethod
    def transition(self, current: ClaimStatus, target: ClaimStatus) -> TransitionResult:
        """Validate (and effect) a status transition."""

    @abstractmethod
    def derive_status(self, confidence: float | None) -> ClaimStatus:
        """Derive a status from a confidence value."""


class ClaimRevisionStore(ABC):
    """Append-only, immutable claim revision history."""

    @abstractmethod
    def latest(self, claim_id: str) -> ClaimRevision | None:
        """Return the latest revision for ``claim_id``."""

    @abstractmethod
    def history(self, claim_id: str) -> ClaimRevisionHistory:
        """Return the immutable history for ``claim_id``."""

    @abstractmethod
    def append(self, claim_id: str, revision: ClaimRevision) -> ClaimRevisionHistory:
        """Append a revision; never overwrite prior revisions."""


class ClaimRepository(ABC):
    """Read/write access to canonical claims (no persistence contract)."""

    @abstractmethod
    def get(self, claim_id: str) -> CanonicalClaim | None:
        """Return the canonical claim by id, if present."""

    @abstractmethod
    def add(self, claim: CanonicalClaim) -> CanonicalClaim:
        """Add a canonical claim; idempotent by deterministic id.

        Returns the stored (possibly pre-existing) claim.
        """

    @abstractmethod
    def find_relevant(
        self,
        *,
        evidence_ids: tuple[str, ...] = (),
        query: str = "",
        min_confidence: float | None = None,
        limit: int = 10,
    ) -> tuple[CanonicalClaim, ...]:
        """Return claims relevant to evidence/query, relevance-ordered."""

    @abstractmethod
    def related(
        self, claim_id: str, relationship: RelationshipType
    ) -> tuple[CanonicalClaim, ...]:
        """Return claims related to ``claim_id`` by ``relationship``."""

    @abstractmethod
    def provenance(self, claim_id: str) -> ClaimProvenance | None:
        """Return the provenance bound to ``claim_id``."""

    @abstractmethod
    def confidence_factors(self, claim_id: str) -> ConfidenceFactors | None:
        """Return the explainable confidence factors for ``claim_id``."""
