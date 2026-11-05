"""ERIE Provider Registry.

The Provider Registry is the third executable Platform service. It consumes
adapter registrations and the Dependency Resolver, and answers one question:
which provider implementations are available to satisfy a requested capability?

The registry discovers and resolves. It never instantiates providers and never
invokes external services. Providers are metadata only.

Provider model:

  - Each :class:`ProviderRegistration` is immutable metadata: ``provider_id``,
    ``provider_name``, ``provider_type``, ``version``, ``capabilities``
    (semantic names as :class:`ProviderCapability`), ``priority``, and
    ``metadata``.
  - Provider types are extensible: the six built-in
    :class:`ProviderType` values (llm, embedding, storage, retrieval,
    messaging, custom) plus additional types registered at runtime with
    :meth:`ProviderRegistry.register_provider_type`.

Resolution model:

  - ``resolve_provider(capability)`` returns a :class:`ProviderSelection`
    choosing the preferred registration for a capability.
  - Selection order is ``(-priority, provider_name, version, provider_id)``:
    highest priority first, then name, version, and id as tie-breakers. The
    result never depends on insertion order.

Determinism contract:

  - Listing and capability queries are sorted deterministically; priority
    participates in resolution, name/version/id in tie-breaks.
  - Single-process deterministic behavior only: no locks, no async, no
    concurrency, no synchronization.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.platform.exceptions import (
    DuplicateProviderError,
    PlatformValidationError,
    ProviderResolutionError,
    UnknownProviderError,
)

__all__ = [
    "ProviderCapability",
    "ProviderRegistration",
    "ProviderRegistry",
    "ProviderSelection",
    "ProviderSummary",
    "ProviderType",
]


class ProviderType(StrEnum):
    """Built-in provider categories.

    Extensible by convention: additional types are registered at runtime on a
    :class:`ProviderRegistry` with ``register_provider_type``.
    """

    LLM = "llm"
    EMBEDDING = "embedding"
    STORAGE = "storage"
    RETRIEVAL = "retrieval"
    MESSAGING = "messaging"
    CUSTOM = "custom"


@dataclass(frozen=True)
class ProviderCapability:
    """A semantic capability name a provider may advertise."""

    name: str


@dataclass(frozen=True)
class ProviderRegistration:
    """Immutable metadata registration for one provider.

    ``capabilities`` is a tuple of :class:`ProviderCapability` names the
    provider advertises; ``priority`` orders resolution (higher wins);
    ``metadata`` is an arbitrary read-only map. No provider object is ever
    created from this record.
    """

    provider_id: str
    provider_name: str
    provider_type: str
    version: str
    capabilities: tuple[ProviderCapability, ...] = ()
    priority: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderSelection:
    """The preferred provider registration for a requested capability."""

    capability: str
    provider: ProviderRegistration


@dataclass(frozen=True)
class ProviderSummary:
    """Deterministic counts describing a provider registry."""

    provider_count: int
    capability_count: int
    type_count: int


def _list_key(registration: ProviderRegistration) -> tuple[str, str, str, str]:
    """Deterministic listing key independent of insertion order."""
    return (
        registration.provider_type,
        registration.provider_name.lower(),
        registration.version,
        registration.provider_id,
    )


def _resolution_key(registration: ProviderRegistration) -> tuple[int, str, str, str]:
    """Deterministic resolution key: highest priority first."""
    return (
        -registration.priority,
        registration.provider_name.lower(),
        registration.version,
        registration.provider_id,
    )


def _capability_name(value: str | ProviderCapability) -> str:
    """Resolve a query into a canonical capability name."""
    if isinstance(value, ProviderCapability):
        return value.name
    return str(value).strip()


def _canonical_type(provider_type: str, custom_types: set[str]) -> str:
    """Resolve and validate a provider type against built-ins and customs."""
    text = str(provider_type).strip()
    if not text:
        raise PlatformValidationError("provider_type is required.")
    if text in ProviderType:
        return ProviderType(text).value
    if text in custom_types:
        return text
    raise PlatformValidationError(f"unknown provider_type {provider_type!r}.")


def _canonical(
    registration: ProviderRegistration, custom_types: set[str]
) -> ProviderRegistration:
    """Validate required fields and return a normalized registration."""
    if not registration.provider_id or not registration.provider_id.strip():
        raise PlatformValidationError("provider_id is required.")
    if not registration.provider_name or not registration.provider_name.strip():
        raise PlatformValidationError("provider_name is required.")
    if not registration.version or not registration.version.strip():
        raise PlatformValidationError("version is required.")
    provider_type = _canonical_type(registration.provider_type, custom_types)
    if not registration.capabilities:
        raise PlatformValidationError(
            f"provider {registration.provider_id!r} must declare at least "
            "one capability."
        )
    seen: set[str] = set()
    capabilities: list[ProviderCapability] = []
    for capability in registration.capabilities:
        name = capability.name.strip()
        if not name:
            raise PlatformValidationError(
                f"provider {registration.provider_id!r} declares an empty "
                "capability name."
            )
        if name in seen:
            raise PlatformValidationError(
                f"provider {registration.provider_id!r} declares duplicate "
                f"capability {name!r}."
            )
        seen.add(name)
        capabilities.append(ProviderCapability(name=name))
    return ProviderRegistration(
        provider_id=registration.provider_id.strip(),
        provider_name=registration.provider_name.strip(),
        provider_type=provider_type,
        version=registration.version.strip(),
        capabilities=tuple(capabilities),
        priority=registration.priority,
        metadata=deepcopy(registration.metadata),
    )


class ProviderRegistry:
    """In-memory catalog of provider metadata registrations.

    Deterministic single-process behavior. ``register_provider`` rejects
    duplicate ``provider_id`` values; ``unregister_provider`` and
    ``get_provider`` require an existing ``provider_id``; ``resolve_provider``
    raises :class:`ProviderResolutionError` when no provider satisfies a
    capability. Additional provider types may be registered at runtime with
    :meth:`register_provider_type`.
    """

    def __init__(self) -> None:
        self._providers: dict[str, ProviderRegistration] = {}
        self._custom_types: set[str] = set()

    def register_provider_type(self, provider_type: str) -> str:
        """Register an additional provider type, returning its canonical name.

        Built-in :class:`ProviderType` values are idempotent; unknown names are
        added to this registry's custom type set.
        """
        text = str(provider_type).strip()
        if not text:
            raise PlatformValidationError("provider_type is required.")
        if text not in ProviderType:
            self._custom_types.add(text)
        return text

    def is_known_type(self, provider_type: str) -> bool:
        """Return whether a provider type is built-in or registered."""
        text = str(provider_type).strip()
        return text in ProviderType or text in self._custom_types

    def known_types(self) -> tuple[str, ...]:
        """Return all known provider type values, sorted."""
        return tuple(
            sorted({member.value for member in ProviderType} | self._custom_types)
        )

    def register_provider(
        self, registration: ProviderRegistration
    ) -> ProviderRegistration:
        """Register a provider, rejecting a duplicate provider_id."""
        canonical = _canonical(registration, self._custom_types)
        if canonical.provider_id in self._providers:
            raise DuplicateProviderError(
                f"provider {canonical.provider_id!r} is already registered."
            )
        self._providers[canonical.provider_id] = canonical
        return canonical

    def unregister_provider(self, provider_id: str) -> ProviderRegistration:
        """Remove a provider registration and return it."""
        try:
            return self._providers.pop(provider_id)
        except KeyError:
            raise UnknownProviderError(
                f"provider {provider_id!r} is not registered."
            ) from None

    def contains_provider(self, provider_id: str) -> bool:
        """Return whether a provider_id is registered."""
        return provider_id in self._providers

    def get_provider(self, provider_id: str) -> ProviderRegistration:
        """Return the registration for a provider_id."""
        try:
            return self._providers[provider_id]
        except KeyError:
            raise UnknownProviderError(
                f"provider {provider_id!r} is not registered."
            ) from None

    def list_providers(self) -> tuple[ProviderRegistration, ...]:
        """Return all providers sorted by type, name, then version."""
        return tuple(sorted(self._providers.values(), key=_list_key))

    def list_by_type(
        self, provider_type: str
    ) -> tuple[ProviderRegistration, ...]:
        """Return providers of one type, sorted by name then version."""
        text = str(provider_type).strip()
        return tuple(
            sorted(
                (p for p in self._providers.values() if p.provider_type == text),
                key=_list_key,
            )
        )

    def providers_for_capability(
        self, capability: str | ProviderCapability
    ) -> tuple[ProviderRegistration, ...]:
        """Return providers advertising a capability, ordered by resolution."""
        name = _capability_name(capability)
        matches = [
            p
            for p in self._providers.values()
            if any(c.name == name for c in p.capabilities)
        ]
        return tuple(sorted(matches, key=_resolution_key))

    def resolve_provider(
        self, capability: str | ProviderCapability
    ) -> ProviderSelection:
        """Return the preferred provider registration for a capability.

        Ordering is highest priority first, then provider name, version, and
        provider id. Raises :class:`ProviderResolutionError` when no provider
        satisfies the capability.
        """
        name = _capability_name(capability)
        candidates = self.providers_for_capability(name)
        if not candidates:
            raise ProviderResolutionError(
                f"no provider satisfies capability {name!r}."
            )
        return ProviderSelection(capability=name, provider=candidates[0])

    def summary(self) -> ProviderSummary:
        """Derive deterministic counts for this registry."""
        types = {p.provider_type for p in self._providers.values()}
        capabilities = {
            c.name for p in self._providers.values() for c in p.capabilities
        }
        return ProviderSummary(
            provider_count=len(self._providers),
            capability_count=len(capabilities),
            type_count=len(types),
        )

    def clear(self) -> None:
        """Remove every provider registration and registered custom type."""
        self._providers.clear()
        self._custom_types.clear()
