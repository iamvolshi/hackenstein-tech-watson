"""Explanation-domain contracts.

Defines engine interfaces only — what the Explanation engine requires of any
storage/analysis backend. No implementations.

The Explanation engine is the engine's authoritative explainability layer. It
organizes deterministic engine facts into an explainable graph; it never
performs reasoning and never generates text.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.explanation.models import (
    Explanation,
    ExplanationChain,
    ExplanationEdge,
    ExplanationIdentity,
    ExplanationNode,
    ExplanationNodeKind,
    ExplanationReference,
    ExplanationSummary,
)

__all__ = [
    "ExplanationEngine",
    "ExplanationRepository",
    "ExplanationValidator",
    "ExplanationIdentityProvider",
    "create_explanation_for_root",
    "get_explanation",
    "upsert_explanation",
    "is_explanation_id",
    "canonical_explanation_id",
    "ExplanationIdentity",
]


def is_explanation_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an explanation id (``explanation_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith("explanation_")


def canonical_explanation_id(
    root_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.explanation.identity import canonical_explanation_id as _cid

    return _cid(root_reference, schema_version=schema_version)


def create_explanation_for_root(
    engine: "ExplanationEngine",
    root_reference: str,
    *,
    root_kind: ExplanationNodeKind | None = None,
    nodes: tuple[ExplanationNode, ...] | None = None,
    edges: tuple[ExplanationEdge, ...] | None = None,
    references: tuple[ExplanationReference, ...] | None = None,
) -> Explanation:
    """Create a deterministic explanation rooted at a reference."""
    return engine.create_explanation(
        root_reference,
        root_kind=root_kind,
        nodes=nodes,
        edges=edges,
        references=references,
    )


def get_explanation(
    repo: "ExplanationRepository", explanation_id: str
) -> Explanation | None:
    """Fetch an explanation by its deterministic ``explanation_`` id."""
    if not is_explanation_id(explanation_id):
        from erie.explanation.exceptions import ExplanationIdentityError

        raise ExplanationIdentityError(
            f"{explanation_id!r} is not a valid canonical explanation id."
        )
    return repo.get_explanation(explanation_id)


def upsert_explanation(
    repo: "ExplanationRepository", explanation: Explanation
) -> Explanation:
    """Upsert an explanation (idempotent by deterministic canonical id)."""
    return repo.upsert_explanation(explanation)


@runtime_checkable
class ExplanationEngine(Protocol):
    """State backend contract for the ERIE explanation layer.

    Implementations must be deterministic: identical inputs must produce
    identical Explanations (same explanation_id, chains, and summary).
    """

    @abstractmethod
    def create_explanation(
        self,
        root_reference: str,
        *,
        root_kind: ExplanationNodeKind | None = None,
        nodes: tuple[ExplanationNode, ...] | None = None,
        edges: tuple[ExplanationEdge, ...] | None = None,
        references: tuple[ExplanationReference, ...] | None = None,
    ) -> Explanation:
        """Create a deterministic explanation rooted at a reference."""

    @abstractmethod
    def add_edge(self, explanation: Explanation, edge: ExplanationEdge) -> Explanation:
        """Return a new explanation with an edge added (immutable)."""

    @abstractmethod
    def derive_chains(self, explanation: Explanation) -> tuple[ExplanationChain, ...]:
        """Derive the deterministic explanation chains."""

    @abstractmethod
    def derive_summary(self, explanation: Explanation) -> ExplanationSummary:
        """Derive the immutable explanation summary."""


@runtime_checkable
class ExplanationRepository(Protocol):
    """Storage contract the Explanation engine requires of any backend.

    All reads are by deterministic explanation id.
    """

    @abstractmethod
    def get_explanation(self, explanation_id: str) -> Explanation | None:
        """Return the explanation with ``explanation_`` id, or None."""

    @abstractmethod
    def upsert_explanation(self, explanation: Explanation) -> Explanation:
        """Insert or replace ``explanation`` (idempotent by explanation id)."""

    @abstractmethod
    def get_explanation_by_root(self, root_reference: str) -> Explanation | None:
        """Return the explanation for a root reference, or None."""


@runtime_checkable
class ExplanationValidator(Protocol):
    """Validation contract for explanation objects."""

    @abstractmethod
    def validate_explanation(self, explanation: Explanation) -> bool:
        """Return True if the explanation passes engine validation."""

    @abstractmethod
    def validate_edge(self, edge: ExplanationEdge) -> bool:
        """Return True if the edge is valid."""


@runtime_checkable
class ExplanationIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for explanations."""

    @abstractmethod
    def canonical_explanation_id(
        self, root_reference: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic explanation id from root reference."""
