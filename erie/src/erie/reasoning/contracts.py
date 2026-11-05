"""Reasoning-domain contracts.

Defines engine interfaces only — what the Reasoning engine requires of any
analysis backend. No implementations.

The Reasoning engine is the deterministic analysis layer. It evaluates
Investigations and produces ReasoningResults without mutating the underlying
domains.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.reasoning.models import (
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningFinding,
    ReasoningGap,
    ReasoningRecommendation,
    ReasoningResult,
)

__all__ = [
    "ReasoningEngine",
    "ReasoningValidator",
    "ReasoningIdentityProvider",
    "evaluate_investigation",
    "derive_findings",
    "derive_conflicts",
    "derive_gaps",
    "derive_recommendations",
    "calculate_confidence",
    "is_reasoning_id",
    "canonical_reasoning_id",
]


def is_reasoning_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a reasoning id (``reasoning_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith("reasoning_")


def canonical_reasoning_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.reasoning.identity import canonical_reasoning_id as _cid

    return _cid(investigation_canonical_id, schema_version=schema_version)


def evaluate_investigation(
    engine: "ReasoningEngine",
    investigation: Investigation | CanonicalInvestigation,
) -> ReasoningResult:
    """Evaluate an investigation, producing a deterministic ReasoningResult."""
    return engine.evaluate_investigation(investigation)


def derive_findings(
    engine: "ReasoningEngine",
    result: ReasoningResult,
) -> tuple[ReasoningFinding, ...]:
    """Derive findings from an existing reasoning result."""
    return engine.derive_findings(result)


def derive_conflicts(
    engine: "ReasoningEngine",
    investigation: Investigation | CanonicalInvestigation,
) -> tuple[ReasoningConflict, ...]:
    """Derive conflicts from an investigation."""
    return engine.derive_conflicts(investigation)


def derive_gaps(
    engine: "ReasoningEngine",
    investigation: Investigation | CanonicalInvestigation,
) -> tuple[ReasoningGap, ...]:
    """Derive gaps from an investigation."""
    return engine.derive_gaps(investigation)


def derive_recommendations(
    engine: "ReasoningEngine",
    result: ReasoningResult,
) -> tuple[ReasoningRecommendation, ...]:
    """Derive recommendations from an existing reasoning result."""
    return engine.derive_recommendations(result)


def calculate_confidence(
    engine: "ReasoningEngine",
    result: ReasoningResult,
) -> ReasoningConfidence:
    """Calculate the overall reasoning confidence from a result."""
    return engine.calculate_confidence(result)


@runtime_checkable
class ReasoningEngine(Protocol):
    """Analysis backend contract for the ERIE reasoning layer.

    Implementations must be deterministic: identical inputs must produce
    identical ReasoningResults (same reasoning_id).
    """

    @abstractmethod
    def evaluate_investigation(
        self, investigation: Investigation | CanonicalInvestigation
    ) -> ReasoningResult:
        """Evaluate an investigation and return deterministic conclusions."""

    @abstractmethod
    def derive_findings(self, result: ReasoningResult) -> tuple[ReasoningFinding, ...]:
        """Derive findings (supported/contradicted/etc) from a reasoning result."""

    @abstractmethod
    def derive_conflicts(
        self, investigation: Investigation | CanonicalInvestigation
    ) -> tuple[ReasoningConflict, ...]:
        """Derive semantic conflicts (claim/evidence/chronology/entity)."""

    @abstractmethod
    def derive_gaps(
        self, investigation: Investigation | CanonicalInvestigation
    ) -> tuple[ReasoningGap, ...]:
        """Derive gaps (insufficient evidence, missing entities, etc)."""

    @abstractmethod
    def derive_recommendations(
        self, result: ReasoningResult
    ) -> tuple[ReasoningRecommendation, ...]:
        """Derive deterministic recommendations from a reasoning result."""

    @abstractmethod
    def calculate_confidence(self, result: ReasoningResult) -> ReasoningConfidence:
        """Calculate the overall reasoning confidence from a result."""


@runtime_checkable
class ReasoningValidator(Protocol):
    """Validation contract for reasoning results."""

    @abstractmethod
    def validate_reasoning_result(self, result: ReasoningResult) -> bool:
        """Return True if the reasoning result passes validation."""

    @abstractmethod
    def validate_investigation_input(
        self, investigation: Investigation | CanonicalInvestigation
    ) -> bool:
        """Return True if the investigation input is valid for reasoning."""


@runtime_checkable
class ReasoningIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for reasoning results."""

    @abstractmethod
    def canonical_reasoning_id(
        self, investigation_canonical_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic reasoning id from investigation canonical id."""
