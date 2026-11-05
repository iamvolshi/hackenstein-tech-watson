"""Decision-domain contracts.

Defines engine interfaces only — what the Decision engine requires of any
storage/analysis backend. No implementations.

The Decision engine is the canonical audit record for every deterministic
choice made throughout the ERIE engine. It records choices — it never makes
them.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.decision.models import (
    Decision,
    DecisionAlternative,
    DecisionChoice,
    DecisionEvidence,
    DecisionIdentity,
    DecisionJustification,
    DecisionSummary,
    DecisionType,
)

__all__ = [
    "DecisionEngine",
    "DecisionRepository",
    "DecisionValidator",
    "DecisionIdentityProvider",
    "create_decision_record",
    "get_decision",
    "upsert_decision",
    "is_decision_id",
    "canonical_decision_id",
    "DecisionIdentity",
]


def is_decision_id(did: str | None) -> bool:
    """True if ``did`` looks like a decision id (``decision_`` prefix)."""
    return bool(did) and isinstance(did, str) and did.startswith("decision_")


def canonical_decision_id(
    decision_type: DecisionType,
    selected_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.decision.identity import canonical_decision_id as _cid

    return _cid(
        decision_type, selected_reference, schema_version=schema_version
    )


def create_decision_record(
    engine: "DecisionEngine",
    choice: DecisionChoice,
    *,
    alternatives: tuple[DecisionAlternative, ...] | None = None,
    evidence: tuple[DecisionEvidence, ...] | None = None,
    justification: DecisionJustification | None = None,
) -> Decision:
    """Create a deterministic decision record."""
    return engine.create_decision(
        choice,
        alternatives=alternatives,
        evidence=evidence,
        justification=justification,
    )


def get_decision(
    repo: "DecisionRepository", decision_id: str
) -> Decision | None:
    """Fetch a decision by its deterministic ``decision_`` id."""
    if not is_decision_id(decision_id):
        from erie.decision.exceptions import DecisionIdentityError

        raise DecisionIdentityError(
            f"{decision_id!r} is not a valid canonical decision id."
        )
    return repo.get_decision(decision_id)


def upsert_decision(repo: "DecisionRepository", decision: Decision) -> Decision:
    """Upsert a decision (idempotent by deterministic canonical id)."""
    return repo.upsert_decision(decision)


@runtime_checkable
class DecisionEngine(Protocol):
    """State backend contract for the ERIE decision layer.

    Implementations must be deterministic: identical inputs must produce
    identical Decisions (same decision_id and derived summary).
    """

    @abstractmethod
    def create_decision(
        self,
        choice: DecisionChoice,
        *,
        alternatives: tuple[DecisionAlternative, ...] | None = None,
        evidence: tuple[DecisionEvidence, ...] | None = None,
        justification: DecisionJustification | None = None,
    ) -> Decision:
        """Create a deterministic decision record."""

    @abstractmethod
    def add_alternative(
        self, decision: Decision, alternative: DecisionAlternative
    ) -> Decision:
        """Return a new decision with an alternative added (immutable)."""

    @abstractmethod
    def attach_evidence(
        self, decision: Decision, evidence: DecisionEvidence
    ) -> Decision:
        """Return a new decision with supporting evidence attached."""

    @abstractmethod
    def derive_summary(self, decision: Decision) -> DecisionSummary:
        """Derive the immutable decision summary."""


@runtime_checkable
class DecisionRepository(Protocol):
    """Storage contract the Decision engine requires of any backend.

    All reads are by deterministic decision id.
    """

    @abstractmethod
    def get_decision(self, decision_id: str) -> Decision | None:
        """Return the decision with ``decision_`` id, or None."""

    @abstractmethod
    def upsert_decision(self, decision: Decision) -> Decision:
        """Insert or replace ``decision`` (idempotent by decision id)."""

    @abstractmethod
    def get_decisions_by_type(
        self, decision_type: DecisionType
    ) -> tuple[Decision, ...]:
        """Return all decisions of a given type."""


@runtime_checkable
class DecisionValidator(Protocol):
    """Validation contract for decision objects."""

    @abstractmethod
    def validate_decision(self, decision: Decision) -> bool:
        """Return True if the decision passes engine validation."""

    @abstractmethod
    def validate_choice(self, choice: DecisionChoice) -> bool:
        """Return True if the choice is internally consistent."""


@runtime_checkable
class DecisionIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for decisions."""

    @abstractmethod
    def canonical_decision_id(
        self, decision_type: DecisionType, selected_reference: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic decision id from type + selected reference."""
