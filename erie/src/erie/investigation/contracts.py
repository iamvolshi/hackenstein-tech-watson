"""Investigation-domain contracts.

Defines engine interfaces only — what the Investigation engine requires of any
storage backend. No implementations.

Consumers supply storage via these contracts, keeping ERIE's architecture
independent of Firestore, Firebase, and application code.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.investigation.exceptions import (
    InvestigationConflictError,
    InvestigationIdentityError,
    InvestigationNotFoundError,
)
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationReference,
)

__all__ = [
    "InvestigationRepository",
    "InvestigationValidator",
    "InvestigationIdentityProvider",
    "get_investigation",
    "upsert_investigation",
    "insert_investigation",
    "is_investigation_id",
    "is_canonical_investigation_id",
    "resolve_investigation",
]


def is_investigation_id(iid: str | None) -> bool:
    """True if ``iid`` is a non-empty investigation identifier string."""
    return bool(iid) and isinstance(iid, str) and bool(str(iid).strip())


def is_canonical_investigation_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a canonical investigation id."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("investigation_")


def get_investigation(repo: "InvestigationRepository", iid: str) -> Investigation | None:
    """Fetch an investigation by its ``investigation_`` canonical id."""
    if not is_canonical_investigation_id(iid):
        raise InvestigationIdentityError(
            f"{iid!r} is not a valid canonical investigation id."
        )
    return repo.get_investigation(iid)


def upsert_investigation(
    repo: "InvestigationRepository", investigation: Investigation
) -> Investigation:
    """Upsert an investigation (idempotent by deterministic canonical id)."""
    return repo.upsert_investigation(investigation)


def insert_investigation(
    repo: "InvestigationRepository", investigation: Investigation
) -> Investigation:
    """Insert a new investigation (engine-level create, not upsert)."""
    if repo.get_investigation(investigation.canonical_id) is not None:
        raise InvestigationConflictError(
            f"Investigation {investigation.canonical_id!r} already exists."
        )
    return repo.upsert_investigation(investigation)


def resolve_investigation(
    repo: "InvestigationRepository", iid: str
) -> CanonicalInvestigation:
    """Resolve an investigation id to its canonical form.

    Raises :class:`InvestigationNotFoundError` if no canonical exists.
    """
    investigation = get_investigation(repo, iid)
    if investigation is None:
        raise InvestigationNotFoundError(f"Investigation {iid!r} not found.")
    from erie.investigation.identity import canonical_investigation_id

    cid = canonical_investigation_id(investigation.investigation_id)
    canonical = repo.get_canonical_investigation(cid)
    if canonical is None:
        raise InvestigationNotFoundError(
            f"No canonical investigation for {iid!r} (expected {cid!r})."
        )
    return canonical


@runtime_checkable
class InvestigationRepository(Protocol):
    """Storage contract the Investigation engine requires of any backend.

    All reads are by deterministic canonical id. All writes upsert.
    """

    @abstractmethod
    def get_investigation(self, canonical_id: str) -> Investigation | None:
        """Return the investigation with ``investigation_`` id, or None."""
        ...

    @abstractmethod
    def upsert_investigation(self, investigation: Investigation) -> Investigation:
        """Insert or replace ``investigation`` (idempotent by canonical id)."""
        ...

    @abstractmethod
    def get_canonical_investigation(
        self, canonical_id: str
    ) -> CanonicalInvestigation | None:
        """Return the canonical investigation by canonical id, or None."""
        ...

    @abstractmethod
    def upsert_canonical_investigation(
        self, canonical: CanonicalInvestigation
    ) -> CanonicalInvestigation:
        """Insert or replace the canonical investigation."""
        ...

    @abstractmethod
    def list_references(
        self,
        canonical_id: str,
        *,
        kind: str | None = None,
    ) -> tuple[InvestigationReference, ...]:
        """List references for an investigation (optionally filtered by kind)."""
        ...


@runtime_checkable
class InvestigationValidator(Protocol):
    """Validation contract for investigation objects."""

    @abstractmethod
    def validate_investigation(self, investigation: Investigation) -> bool:
        """Return True if the investigation passes engine validation."""
        ...

    @abstractmethod
    def validate_canonical_investigation(
        self, canonical: CanonicalInvestigation
    ) -> bool:
        """Return True if the canonical investigation passes validation."""
        ...

    @abstractmethod
    def validate_statistics(self, investigation: Investigation) -> bool:
        """Return True if the investigation's statistics are consistent."""
        ...


@runtime_checkable
class InvestigationIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity generation for investigations."""

    @abstractmethod
    def canonical_investigation_id(
        self, investigation_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic canonical id for an investigation_id."""

    @abstractmethod
    def normalize_investigation_id(self, iid: str | None) -> str:
        """Normalize an investigation id for identity derivation."""
