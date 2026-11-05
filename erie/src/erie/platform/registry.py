"""ERIE Adapter Registry.

The Adapter Registry is the first executable Platform service. It is an
in-memory, single-process catalog of Platform adapters. It never instantiates
adapters, never performs dependency injection, and never opens network or
provider connections — it only tracks registration facts.

Determinism contract:

  - ``list()`` and ``list_by_type()`` return registrations sorted by
    ``adapter_type``, then ``adapter_name``, then ``version``, with
    ``adapter_id`` as a final tie-breaker so the result never depends on
    insertion order.
  - The registry is not thread-safe and applies no locking; concurrency is
    out of scope.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.platform.exceptions import (
    DuplicateAdapterError,
    InvalidAdapterError,
    UnknownAdapterError,
)


class AdapterType(StrEnum):
    """Semantic adapter categories.

    Extensible by convention: new categories are added as new members without
    altering existing ones.
    """

    STORAGE = "storage"
    PROVIDER = "provider"
    RETRIEVAL = "retrieval"
    MESSAGING = "messaging"
    RUNTIME = "runtime"
    APPLICATION = "application"
    CUSTOM = "custom"


@dataclass(frozen=True)
class AdapterRegistration:
    """Immutable registration record for one Platform adapter.

    ``dependencies`` and ``optional_dependencies`` are adapter ids the adapter
    requires or may use; they carry no object references. ``capabilities`` is
    a tuple of capability ids the adapter exposes; ``metadata`` is an arbitrary
    read-only map of registration facts. All default to empty and are never
    shared by reference.
    """

    adapter_id: str
    adapter_type: AdapterType
    adapter_name: str
    version: str
    dependencies: tuple[str, ...] = ()
    optional_dependencies: tuple[str, ...] = ()
    capabilities: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


def _coerce_type(value: Any) -> AdapterType:
    """Resolve an adapter type, accepting members or their value strings."""
    if isinstance(value, AdapterType):
        return value
    try:
        return AdapterType(str(value))
    except ValueError:
        raise InvalidAdapterError(
            f"adapter_type must be a valid AdapterType, got {value!r}."
        ) from None


def _canonical(adapter: AdapterRegistration) -> AdapterRegistration:
    """Validate required fields and return a normalized registration."""
    if not adapter.adapter_id or not str(adapter.adapter_id).strip():
        raise InvalidAdapterError("adapter_id is required.")
    if not adapter.adapter_name or not str(adapter.adapter_name).strip():
        raise InvalidAdapterError("adapter_name is required.")
    if not adapter.version or not str(adapter.version).strip():
        raise InvalidAdapterError("version is required.")
    return AdapterRegistration(
        adapter_id=str(adapter.adapter_id).strip(),
        adapter_type=_coerce_type(adapter.adapter_type),
        adapter_name=str(adapter.adapter_name).strip(),
        version=str(adapter.version).strip(),
        dependencies=tuple(adapter.dependencies),
        optional_dependencies=tuple(adapter.optional_dependencies),
        capabilities=tuple(adapter.capabilities),
        metadata=deepcopy(adapter.metadata),
    )


def _sort_key(adapter: AdapterRegistration) -> tuple[str, str, str, str]:
    """Deterministic sort key independent of insertion order."""
    return (
        adapter.adapter_type.value,
        adapter.adapter_name.lower(),
        adapter.version,
        adapter.adapter_id,
    )


class AdapterRegistry:
    """In-memory catalog of Platform adapter registrations.

    Deterministic single-process behavior. ``register`` rejects duplicate
    ``adapter_id`` values; ``replace`` and ``unregister`` require an existing
    ``adapter_id``; lookups of unknown ids raise :class:`UnknownAdapterError`.
    """

    def __init__(self) -> None:
        self._adapters: dict[str, AdapterRegistration] = {}

    def register(self, adapter: AdapterRegistration) -> AdapterRegistration:
        """Register an adapter, rejecting a duplicate adapter_id."""
        canonical = _canonical(adapter)
        if canonical.adapter_id in self._adapters:
            raise DuplicateAdapterError(
                f"adapter {canonical.adapter_id!r} is already registered."
            )
        self._adapters[canonical.adapter_id] = canonical
        return canonical

    def replace(self, adapter: AdapterRegistration) -> AdapterRegistration:
        """Replace an existing registration, preserving deterministic order."""
        canonical = _canonical(adapter)
        if canonical.adapter_id not in self._adapters:
            raise UnknownAdapterError(
                f"cannot replace adapter {canonical.adapter_id!r}: not registered."
            )
        self._adapters[canonical.adapter_id] = canonical
        return canonical

    def unregister(self, adapter_id: str) -> AdapterRegistration:
        """Remove a registration and return it."""
        try:
            return self._adapters.pop(adapter_id)
        except KeyError:
            raise UnknownAdapterError(
                f"adapter {adapter_id!r} is not registered."
            ) from None

    def contains(self, adapter_id: str) -> bool:
        """Return whether an adapter_id is registered."""
        return adapter_id in self._adapters

    def get(self, adapter_id: str) -> AdapterRegistration:
        """Return the registration for an adapter_id."""
        try:
            return self._adapters[adapter_id]
        except KeyError:
            raise UnknownAdapterError(
                f"adapter {adapter_id!r} is not registered."
            ) from None

    def list(self) -> tuple[AdapterRegistration, ...]:
        """Return all registrations sorted by type, name, then version."""
        return tuple(sorted(self._adapters.values(), key=_sort_key))

    def list_by_type(
        self, adapter_type: AdapterType
    ) -> tuple[AdapterRegistration, ...]:
        """Return registrations of one type, sorted by name then version."""
        resolved = _coerce_type(adapter_type)
        return tuple(
            sorted(
                (
                    a
                    for a in self._adapters.values()
                    if a.adapter_type == resolved
                ),
                key=_sort_key,
            )
        )

    def clear(self) -> None:
        """Remove every registration."""
        self._adapters.clear()
