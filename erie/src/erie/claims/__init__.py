"""Sherlock-derived Claim System for ERIE.

Implements the claim semantics documented in OCME-007
(`KNOWLEDGE_AUDIT.md`, `KNOWLEDGE_INVARIANTS.md`, `ERIE_RECOMMENDATIONS.md`),
preserved verbatim from the SHERLOCK project.

Design rules (OCME-008):
  - No storage. No adapters. No UI. No retrieval/ingression changes.
  - Engine semantics first; implementation details may change.
  - Immutable records throughout; revision history is append-only.
"""

from __future__ import annotations

from erie.claims.confidence import (
    claim_confidence,
)
from erie.claims.contracts import (
    ClaimIdentityProvider,
    ClaimLifecycle,
    ClaimRepository,
    ClaimRevisionStore,
    ClaimValidator,
)
from erie.claims.identity import claim_id
from erie.claims.lifecycle import make_claim, transition_claim_status, update_claim
from erie.claims.models import (
    CanonicalClaim,
    Claim,
    ClaimProvenance,
    ClaimRevision,
    ClaimStatus,
    ConfidenceFactors,
    RevisionType,
    confidence_to_status,
    status_to_confidence_range,
)
from erie.claims.revisions import ClaimRevisionHistory
from erie.claims.transitions import (
    VALID_TRANSITIONS,
    TransitionError,
    can_transition,
    check_transition,
)

__all__ = [
    "CanonicalClaim",
    "Claim",
    "ClaimProvenance",
    "ClaimRevision",
    "ClaimRevisionHistory",
    "ClaimStatus",
    "ConfidenceFactors",
    "RevisionType",
    "VALID_TRANSITIONS",
    "ClaimIdentityProvider",
    "ClaimLifecycle",
    "ClaimRepository",
    "ClaimRevisionStore",
    "ClaimValidator",
    "TransitionError",
    "can_transition",
    "check_transition",
    "claim_confidence",
    "claim_id",
    "confidence_to_status",
    "make_claim",
    "status_to_confidence_range",
    "transition_claim_status",
    "update_claim",
]
