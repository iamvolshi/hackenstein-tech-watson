"""Platform-domain models.

The Platform is responsible for turning the frozen ERIE Engine and ERIE Runtime
into an executable software system. The Platform composes — the Runtime models,
and the Engine defines semantics. A Platform represents one configured ERIE
Platform instance and references a Runtime, an Engine, registered Applications,
and registered Adapters. It owns references only.

Platforms reference the engine and runtime domains (core, runtime, messaging,
delegation, orchestration, persistence) but own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
Configuration, composition, and registry are descriptive only — they never
instantiate objects, never invoke providers, and never execute the runtime.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PlatformConfiguration:
    """Descriptive platform configuration.

    Configuration is descriptive only — it never performs configuration.
    """

    enabled_runtimes: tuple[str, ...] = ()
    enabled_adapters: tuple[str, ...] = ()
    registered_applications: tuple[str, ...] = ()
    available_providers: tuple[str, ...] = ()
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlatformComposition:
    """How runtime services are assembled.

    Composition owns references only — it never assembles.
    """

    runtime_id: str | None = None
    messaging_id: str | None = None
    delegation_id: str | None = None
    orchestration_id: str | None = None
    persistence_id: str | None = None
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlatformRegistry:
    """Platform registrations.

    The registry is semantic only — it never instantiates objects.
    """

    applications: tuple[str, ...] = ()
    adapters: tuple[str, ...] = ()
    providers: tuple[str, ...] = ()
    runtimes: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlatformSummary:
    """Immutable, derived summary of a platform.

    Contains only derived platform information.
    """

    platform_id: str = ""
    application_count: int = 0
    runtime_count: int = 0
    adapter_count: int = 0
    provider_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "application_count",
            "runtime_count",
            "adapter_count",
            "provider_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"PlatformSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class PlatformIdentity:
    """The deterministic identity bundle for a platform.

    ``platform_id`` is derived from the platform name + schema version. Never a
    UUID, timestamp, runtime state, or randomness.
    """

    platform_id: str
    platform_name: str
    schema_version: int = 1


@dataclass(frozen=True)
class Platform:
    """A complete, immutable representation of one configured platform.

    References a Runtime, an Engine, and registered Applications and Adapters.
    The Platform composes — it never instantiates adapters, never invokes
    providers, never executes the runtime, and never modifies the Engine.
    """

    platform_id: str
    platform_name: str
    engine_id: str | None = None
    config: PlatformConfiguration = field(default_factory=PlatformConfiguration)
    composition: PlatformComposition = field(default_factory=PlatformComposition)
    registry: PlatformRegistry = field(default_factory=PlatformRegistry)
    summary: PlatformSummary = field(default_factory=PlatformSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.platform_id


__all__ = [
    "Platform",
    "PlatformComposition",
    "PlatformConfiguration",
    "PlatformIdentity",
    "PlatformRegistry",
    "PlatformSummary",
]
