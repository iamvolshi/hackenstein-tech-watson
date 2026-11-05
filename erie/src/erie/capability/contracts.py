"""Capability-domain contracts.

Defines engine interfaces only — what the Capability engine requires of any
storage/state backend. No implementations.

The Capability engine is the engine's authoritative self-description. It
describes immutable engine capabilities; it never executes, discovers plugins,
or invokes anything.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.capability.models import (
    Capability,
    CapabilityConstraint,
    CapabilityDependency,
    CapabilityIdentity,
    CapabilityInput,
    CapabilityKind,
    CapabilityOutput,
    CapabilitySummary,
)

__all__ = [
    "CapabilityEngine",
    "CapabilityRepository",
    "CapabilityValidator",
    "CapabilityIdentityProvider",
    "create_capability_for_kind",
    "get_capability",
    "upsert_capability",
    "is_capability_id",
    "canonical_capability_id",
    "CapabilityIdentity",
]


def is_capability_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a capability id (``capability_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith("capability_")


def canonical_capability_id(
    capability_name: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.capability.identity import canonical_capability_id as _cid

    return _cid(capability_name, schema_version=schema_version)


def create_capability_for_kind(
    engine: "CapabilityEngine",
    capability_name: str,
    kind: CapabilityKind,
) -> Capability:
    """Create a deterministic capability for a semantic kind."""
    return engine.create_capability(capability_name, kind)


def get_capability(
    repo: "CapabilityRepository", capability_id: str
) -> Capability | None:
    """Fetch a capability by its deterministic ``capability_`` id."""
    if not is_capability_id(capability_id):
        from erie.capability.exceptions import CapabilityIdentityError

        raise CapabilityIdentityError(
            f"{capability_id!r} is not a valid canonical capability id."
        )
    return repo.get_capability(capability_id)


def upsert_capability(
    repo: "CapabilityRepository", capability: Capability
) -> Capability:
    """Upsert a capability (idempotent by deterministic canonical id)."""
    return repo.upsert_capability(capability)


@runtime_checkable
class CapabilityEngine(Protocol):
    """State backend contract for the ERIE capability layer.

    Implementations must be deterministic: identical inputs must produce
    identical Capabilities (same capability_id and derived summary).
    """

    @abstractmethod
    def create_capability(
        self, capability_name: str, kind: CapabilityKind
    ) -> Capability:
        """Create a deterministic capability for a semantic kind."""

    @abstractmethod
    def add_input(self, capability: Capability, input_: CapabilityInput) -> Capability:
        """Return a new capability with an input added."""

    @abstractmethod
    def add_output(self, capability: Capability, output: CapabilityOutput) -> Capability:
        """Return a new capability with an output added."""

    @abstractmethod
    def add_constraint(
        self, capability: Capability, constraint: CapabilityConstraint
    ) -> Capability:
        """Return a new capability with a constraint added."""

    @abstractmethod
    def add_dependency(
        self, capability: Capability, dependency: CapabilityDependency
    ) -> Capability:
        """Return a new capability with a dependency added."""

    @abstractmethod
    def derive_summary(self, capability: Capability) -> CapabilitySummary:
        """Derive the immutable capability summary."""


@runtime_checkable
class CapabilityRepository(Protocol):
    """Storage contract the Capability engine requires of any backend.

    All reads are by deterministic capability id.
    """

    @abstractmethod
    def get_capability(self, capability_id: str) -> Capability | None:
        """Return the capability with ``capability_`` id, or None."""

    @abstractmethod
    def upsert_capability(self, capability: Capability) -> Capability:
        """Insert or replace ``capability`` (idempotent by capability id)."""

    @abstractmethod
    def get_capabilities_by_kind(
        self, kind: CapabilityKind
    ) -> tuple[Capability, ...]:
        """Return all capabilities of a given kind."""


@runtime_checkable
class CapabilityValidator(Protocol):
    """Validation contract for capability objects."""

    @abstractmethod
    def validate_capability(self, capability: Capability) -> bool:
        """Return True if the capability passes engine validation."""

    @abstractmethod
    def validate_dependency(self, dependency: CapabilityDependency) -> bool:
        """Return True if the dependency is valid."""


@runtime_checkable
class CapabilityIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for capabilities."""

    @abstractmethod
    def canonical_capability_id(
        self, capability_name: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic capability id from name."""
