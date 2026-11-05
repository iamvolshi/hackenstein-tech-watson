"""Platform-domain contracts.

Defines interfaces only — what the Platform layer requires of any
registry/storage backend. No implementations.

Platforms consume the Runtime and the Engine. They compose — they never
instantiate adapters, never invoke providers, never execute the runtime, and
never modify the Engine.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.platform.models import (
    Platform,
    PlatformIdentity,
    PlatformSummary,
)
from erie.platform.models import (
    PlatformRegistry as PlatformRegistryModel,
)

__all__ = [
    "PlatformRegistry",
    "PlatformRepository",
    "PlatformValidator",
    "PlatformIdentityProvider",
    "create_platform_for_name",
    "get_platform",
    "upsert_platform",
    "is_platform_id",
    "canonical_platform_id",
    "PlatformIdentity",
]


def is_platform_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a platform id (``platform_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith("platform_")


def canonical_platform_id(
    platform_name: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.platform.identity import canonical_platform_id as _cid

    return _cid(platform_name, schema_version=schema_version)


def create_platform_for_name(
    registry: "PlatformRegistry",
    platform_name: str,
) -> Platform:
    """Create a deterministic platform for a platform name."""
    return registry.create_platform(platform_name)


def get_platform(
    repo: "PlatformRepository", platform_id: str
) -> Platform | None:
    """Fetch a platform by its deterministic ``platform_`` id."""
    if not is_platform_id(platform_id):
        from erie.platform.exceptions import PlatformIdentityError

        raise PlatformIdentityError(
            f"{platform_id!r} is not a valid canonical platform id."
        )
    return repo.get_platform(platform_id)


def upsert_platform(
    repo: "PlatformRepository", platform: Platform
) -> Platform:
    """Upsert a platform (idempotent by deterministic canonical id)."""
    return repo.upsert_platform(platform)


@runtime_checkable
class PlatformRegistry(Protocol):
    """Registry contract for the ERIE platform layer.

    Implementations must be deterministic: identical inputs must produce
    identical Platforms (same platform_id and derived summary).
    """

    @abstractmethod
    def create_platform(self, platform_name: str) -> Platform:
        """Create a deterministic platform."""

    @abstractmethod
    def register_runtime(self, platform: Platform, runtime_id: str) -> Platform:
        """Return a new platform with a runtime registered and enabled."""

    @abstractmethod
    def register_application(
        self, platform: Platform, application_id: str
    ) -> Platform:
        """Return a new platform with an application registered."""

    @abstractmethod
    def register_adapter(self, platform: Platform, adapter_id: str) -> Platform:
        """Return a new platform with an adapter registered and enabled."""

    @abstractmethod
    def register_provider(self, platform: Platform, provider_id: str) -> Platform:
        """Return a new platform with a provider registered and available."""

    @abstractmethod
    def derive_summary(self, platform: Platform) -> PlatformSummary:
        """Derive the immutable platform summary."""


@runtime_checkable
class PlatformRepository(Protocol):
    """Storage contract the Platform layer requires of any backend.

    All reads are by deterministic platform id.
    """

    @abstractmethod
    def get_platform(self, platform_id: str) -> Platform | None:
        """Return the platform with ``platform_`` id, or None."""

    @abstractmethod
    def upsert_platform(self, platform: Platform) -> Platform:
        """Insert or replace ``platform`` (idempotent by id)."""

    @abstractmethod
    def list_platforms(self) -> tuple[Platform, ...]:
        """Return all registered platforms."""


@runtime_checkable
class PlatformValidator(Protocol):
    """Validation contract for platform objects."""

    @abstractmethod
    def validate_platform(self, platform: Platform) -> bool:
        """Return True if the platform passes validation."""

    @abstractmethod
    def validate_registry(self, registry: PlatformRegistryModel) -> bool:
        """Return True if the registry is valid."""


@runtime_checkable
class PlatformIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for platforms."""

    @abstractmethod
    def canonical_platform_id(
        self,
        platform_name: str,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic platform id from the platform name."""
