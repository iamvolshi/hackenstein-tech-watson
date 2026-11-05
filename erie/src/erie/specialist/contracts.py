"""Specialist-domain contracts.

Defines runtime interfaces only — what the Specialist layer requires of any
registry/storage backend. No implementations.

Specialists consume the Runtime. They never mutate Agents, never execute engine
capabilities, never invoke LLMs, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.specialist.models import (
    Specialist,
    SpecialistAssignment,
    SpecialistAvailability,
    SpecialistExpertise,
    SpecialistIdentity,
    SpecialistProfile,
    SpecialistSummary,
)

__all__ = [
    "SpecialistRegistry",
    "SpecialistRepository",
    "SpecialistValidator",
    "SpecialistIdentityProvider",
    "create_specialist_for_agent",
    "get_specialist",
    "upsert_specialist",
    "is_specialist_id",
    "canonical_specialist_id",
    "SpecialistIdentity",
]


def is_specialist_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a specialist id (``specialist_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith("specialist_")


def canonical_specialist_id(
    agent_id: str,
    profile: SpecialistProfile,
    *,
    schema_version: int = 1,
) -> str:
    from erie.specialist.identity import canonical_specialist_id as _cid

    return _cid(agent_id, profile, schema_version=schema_version)


def create_specialist_for_agent(
    engine: "SpecialistRegistry",
    agent_id: str,
    profile: SpecialistProfile,
) -> Specialist:
    """Create a deterministic specialist for an agent and profile."""
    return engine.create_specialist(agent_id, profile)


def get_specialist(
    repo: "SpecialistRepository", specialist_id: str
) -> Specialist | None:
    """Fetch a specialist by its deterministic ``specialist_`` id."""
    if not is_specialist_id(specialist_id):
        from erie.specialist.exceptions import SpecialistIdentityError

        raise SpecialistIdentityError(
            f"{specialist_id!r} is not a valid canonical specialist id."
        )
    return repo.get_specialist(specialist_id)


def upsert_specialist(
    repo: "SpecialistRepository", specialist: Specialist
) -> Specialist:
    """Upsert a specialist (idempotent by deterministic canonical id)."""
    return repo.upsert_specialist(specialist)


@runtime_checkable
class SpecialistRegistry(Protocol):
    """Registry contract for the ERIE specialist layer.

    Implementations must be deterministic: identical inputs must produce
    identical Specialists (same specialist_id and derived summary).
    """

    @abstractmethod
    def create_specialist(
        self, agent_id: str, profile: SpecialistProfile
    ) -> Specialist:
        """Create a deterministic specialist for an agent and profile."""

    @abstractmethod
    def add_expertise(
        self, specialist: Specialist, expertise: SpecialistExpertise
    ) -> Specialist:
        """Return a new specialist with an expertise added."""

    @abstractmethod
    def assign(
        self, specialist: Specialist, assignment: SpecialistAssignment
    ) -> Specialist:
        """Return a new specialist with an assignment added."""

    @abstractmethod
    def change_availability(
        self, specialist: Specialist, availability: SpecialistAvailability
    ) -> Specialist:
        """Return a new specialist with its availability changed."""

    @abstractmethod
    def derive_summary(self, specialist: Specialist) -> SpecialistSummary:
        """Derive the immutable specialist summary."""


@runtime_checkable
class SpecialistRepository(Protocol):
    """Storage contract the Specialist layer requires of any backend.

    All reads are by deterministic specialist id.
    """

    @abstractmethod
    def get_specialist(self, specialist_id: str) -> Specialist | None:
        """Return the specialist with ``specialist_`` id, or None."""

    @abstractmethod
    def upsert_specialist(self, specialist: Specialist) -> Specialist:
        """Insert or replace ``specialist`` (idempotent by specialist id)."""

    @abstractmethod
    def list_specialists(self) -> tuple[Specialist, ...]:
        """Return all registered specialists."""


@runtime_checkable
class SpecialistValidator(Protocol):
    """Validation contract for specialist objects."""

    @abstractmethod
    def validate_specialist(self, specialist: Specialist) -> bool:
        """Return True if the specialist passes validation."""

    @abstractmethod
    def validate_assignment(self, assignment: SpecialistAssignment) -> bool:
        """Return True if the assignment is valid."""


@runtime_checkable
class SpecialistIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for specialists."""

    @abstractmethod
    def canonical_specialist_id(
        self,
        agent_id: str,
        profile: SpecialistProfile,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic specialist id from agent + profile."""
