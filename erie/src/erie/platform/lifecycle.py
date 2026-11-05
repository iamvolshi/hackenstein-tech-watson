"""Platform-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no dependency
injection, no service locators, no provider invocation.

Platforms consume the Runtime and the Engine. They compose — they never
instantiate adapters, never invoke providers, never execute the runtime, and
never modify the Engine.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.platform.exceptions import (
    PlatformCompositionError,
    PlatformValidationError,
)
from erie.platform.identity import (
    canonical_platform_id as _canonical_platform_id,
)
from erie.platform.identity import (
    is_adapter_id,
    is_application_id,
    is_engine_id,
    is_provider_id,
    is_runtime_id,
)
from erie.platform.models import (
    Platform,
    PlatformComposition,
    PlatformConfiguration,
    PlatformIdentity,
    PlatformRegistry,
    PlatformSummary,
)
from erie.platform.validation import (
    compute_summary,
    validate_platform,
    validate_platform_composition,
    validate_platform_configuration,
    validate_platform_identity,
    validate_platform_registry,
    validate_platform_summary,
)

__all__ = [
    "create_platform",
    "create_identity",
    "register_runtime",
    "register_application",
    "register_adapter",
    "register_provider",
    "compose_services",
    "derive_summary",
    "validate",
]


def create_identity(
    platform_name: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic platform_id.

    Raises :class:`PlatformIdentityError` if the inputs are not stable.
    """
    return _canonical_platform_id(
        platform_name,
        schema_version=schema_version,
    )


def _rebuild_platform(platform: Platform, **overrides: Any) -> Platform:
    """Return a new Platform with selected fields overridden (immutable)."""
    return Platform(
        platform_id=overrides.get("platform_id", platform.platform_id),
        platform_name=overrides.get("platform_name", platform.platform_name),
        engine_id=overrides.get("engine_id", platform.engine_id),
        config=overrides.get("config", platform.config),
        composition=overrides.get("composition", platform.composition),
        registry=overrides.get("registry", platform.registry),
        summary=overrides.get("summary", platform.summary),
        metadata=deepcopy(overrides.get("metadata", platform.metadata)),
        schema_version=overrides.get("schema_version", platform.schema_version),
    )


def _finalize(platform: Platform) -> Platform:
    """Rebuild a platform with its derived summary and validate it."""
    rebuilt = _rebuild_platform(
        platform,
        summary=compute_summary(platform),
    )

    result = validate_platform(rebuilt)
    if not result.valid:
        raise PlatformValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return rebuilt


def _append_unique(values: tuple[str, ...], value: str) -> tuple[str, ...]:
    if value in values:
        return values
    return values + (value,)


def create_platform(
    platform_name: str,
    *,
    engine_id: str | None = None,
    config: PlatformConfiguration | None = None,
    composition: PlatformComposition | None = None,
    registry: PlatformRegistry | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Platform:
    """Create a deterministic :class:`Platform`.

    A platform composes the frozen Runtime and Engine — it never executes
    them.
    """
    if not platform_name or not str(platform_name).strip():
        raise PlatformCompositionError(
            "A platform requires a platform name."
        )
    if engine_id is not None and not is_engine_id(engine_id):
        raise PlatformCompositionError(
            "An engine reference must be an 'engine_' id."
        )

    platform_id = _canonical_platform_id(
        platform_name,
        schema_version=schema_version,
    )

    platform = Platform(
        platform_id=platform_id,
        platform_name=str(platform_name).strip(),
        engine_id=engine_id,
        config=config if config is not None else PlatformConfiguration(),
        composition=composition if composition is not None else PlatformComposition(),
        registry=registry if registry is not None else PlatformRegistry(),
        summary=PlatformSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(platform)


def register_runtime(
    platform: Platform,
    runtime_id: str,
) -> Platform:
    """Return a new :class:`Platform` with a runtime registered and enabled."""
    if platform is None:
        raise PlatformCompositionError("Cannot register on a None platform.")
    if not is_runtime_id(runtime_id):
        raise PlatformCompositionError(
            "A runtime registration must be a 'runtime_' id."
        )

    config = PlatformConfiguration(
        enabled_runtimes=_append_unique(platform.config.enabled_runtimes, runtime_id),
        enabled_adapters=platform.config.enabled_adapters,
        registered_applications=platform.config.registered_applications,
        available_providers=platform.config.available_providers,
        description=platform.config.description,
        metadata=deepcopy(platform.config.metadata),
    )
    registry = PlatformRegistry(
        applications=platform.registry.applications,
        adapters=platform.registry.adapters,
        providers=platform.registry.providers,
        runtimes=_append_unique(platform.registry.runtimes, runtime_id),
        metadata=deepcopy(platform.registry.metadata),
    )

    return _finalize(
        _rebuild_platform(
            platform, config=config, registry=registry
        )
    )


def register_application(
    platform: Platform,
    application_id: str,
) -> Platform:
    """Return a new :class:`Platform` with an application registered."""
    if platform is None:
        raise PlatformCompositionError("Cannot register on a None platform.")
    if not is_application_id(application_id):
        raise PlatformCompositionError(
            "An application registration must be an 'application_' id."
        )

    config = PlatformConfiguration(
        enabled_runtimes=platform.config.enabled_runtimes,
        enabled_adapters=platform.config.enabled_adapters,
        registered_applications=_append_unique(
            platform.config.registered_applications, application_id
        ),
        available_providers=platform.config.available_providers,
        description=platform.config.description,
        metadata=deepcopy(platform.config.metadata),
    )
    registry = PlatformRegistry(
        applications=_append_unique(platform.registry.applications, application_id),
        adapters=platform.registry.adapters,
        providers=platform.registry.providers,
        runtimes=platform.registry.runtimes,
        metadata=deepcopy(platform.registry.metadata),
    )

    return _finalize(
        _rebuild_platform(
            platform, config=config, registry=registry
        )
    )


def register_adapter(
    platform: Platform,
    adapter_id: str,
) -> Platform:
    """Return a new :class:`Platform` with an adapter registered and enabled."""
    if platform is None:
        raise PlatformCompositionError("Cannot register on a None platform.")
    if not is_adapter_id(adapter_id):
        raise PlatformCompositionError(
            "An adapter registration must be an 'adapter_' id."
        )

    config = PlatformConfiguration(
        enabled_runtimes=platform.config.enabled_runtimes,
        enabled_adapters=_append_unique(platform.config.enabled_adapters, adapter_id),
        registered_applications=platform.config.registered_applications,
        available_providers=platform.config.available_providers,
        description=platform.config.description,
        metadata=deepcopy(platform.config.metadata),
    )
    registry = PlatformRegistry(
        applications=platform.registry.applications,
        adapters=_append_unique(platform.registry.adapters, adapter_id),
        providers=platform.registry.providers,
        runtimes=platform.registry.runtimes,
        metadata=deepcopy(platform.registry.metadata),
    )

    return _finalize(
        _rebuild_platform(
            platform, config=config, registry=registry
        )
    )


def register_provider(
    platform: Platform,
    provider_id: str,
) -> Platform:
    """Return a new :class:`Platform` with a provider registered and available."""
    if platform is None:
        raise PlatformCompositionError("Cannot register on a None platform.")
    if not is_provider_id(provider_id):
        raise PlatformCompositionError(
            "A provider registration must be a 'provider_' id."
        )

    config = PlatformConfiguration(
        enabled_runtimes=platform.config.enabled_runtimes,
        enabled_adapters=platform.config.enabled_adapters,
        registered_applications=platform.config.registered_applications,
        available_providers=_append_unique(
            platform.config.available_providers, provider_id
        ),
        description=platform.config.description,
        metadata=deepcopy(platform.config.metadata),
    )
    registry = PlatformRegistry(
        applications=platform.registry.applications,
        adapters=platform.registry.adapters,
        providers=_append_unique(platform.registry.providers, provider_id),
        runtimes=platform.registry.runtimes,
        metadata=deepcopy(platform.registry.metadata),
    )

    return _finalize(
        _rebuild_platform(
            platform, config=config, registry=registry
        )
    )


def compose_services(
    platform: Platform,
    *,
    runtime_id: str | None = None,
    messaging_id: str | None = None,
    delegation_id: str | None = None,
    orchestration_id: str | None = None,
    persistence_id: str | None = None,
) -> Platform:
    """Return a new :class:`Platform` with a runtime-service composition.

    Composition owns references only — it never assembles.
    """
    if platform is None:
        raise PlatformCompositionError("Cannot compose on a None platform.")

    composition = PlatformComposition(
        runtime_id=runtime_id,
        messaging_id=messaging_id,
        delegation_id=delegation_id,
        orchestration_id=orchestration_id,
        persistence_id=persistence_id,
    )

    composition_result = validate_platform_composition(composition)
    if not composition_result.valid:
        raise PlatformCompositionError(
            "; ".join(i.message for i in composition_result.issues)
        )

    return _finalize(
        _rebuild_platform(
            platform, composition=composition
        )
    )


def derive_summary(platform: Platform) -> PlatformSummary:
    """Derive the immutable :class:`PlatformSummary`.

    Summary is derived only.
    """
    if platform is None:
        raise PlatformCompositionError("Cannot derive a summary for None.")
    return compute_summary(platform)


def validate(
    obj: (
        Platform
        | PlatformConfiguration
        | PlatformComposition
        | PlatformRegistry
        | PlatformSummary
        | PlatformIdentity
        | None
    ),
) -> Any:
    """Validate a platform object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.platform.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Platform):
        return validate_platform(obj)
    if isinstance(obj, PlatformConfiguration):
        return validate_platform_configuration(obj)
    if isinstance(obj, PlatformComposition):
        return validate_platform_composition(obj)
    if isinstance(obj, PlatformRegistry):
        return validate_platform_registry(obj)
    if isinstance(obj, PlatformSummary):
        return validate_platform_summary(obj)
    if isinstance(obj, PlatformIdentity):
        return validate_platform_identity(obj)
    return ValidationResult.ok()
