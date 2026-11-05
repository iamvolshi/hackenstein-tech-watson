"""Tests for platform validation — invariants, integrity, consistency."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.platform.identity import canonical_platform_id
from erie.platform.lifecycle import (
    compose_services,
    create_platform,
    register_adapter,
    register_application,
    register_provider,
    register_runtime,
)
from erie.platform.models import (
    PlatformComposition,
    PlatformConfiguration,
    PlatformIdentity,
    PlatformRegistry,
)
from erie.platform.validation import (
    ValidationResult,
    validate_platform,
    validate_platform_composition,
    validate_platform_configuration,
    validate_platform_identity,
    validate_platform_registry,
    validate_platform_summary,
)


def make_config() -> PlatformConfiguration:
    return PlatformConfiguration(
        enabled_runtimes=("runtime_1",),
        enabled_adapters=("adapter_1",),
        registered_applications=("application_1",),
        available_providers=("provider_1",),
    )


def make_registry() -> PlatformRegistry:
    return PlatformRegistry(
        applications=("application_1",),
        adapters=("adapter_1",),
        providers=("provider_1",),
        runtimes=("runtime_1",),
    )


def make_platform() -> object:
    platform = create_platform("erie", engine_id="engine_1")
    platform = register_runtime(platform, "runtime_1")
    platform = register_application(platform, "application_1")
    platform = register_adapter(platform, "adapter_1")
    platform = register_provider(platform, "provider_1")
    platform = compose_services(
        platform,
        runtime_id="runtime_1",
        messaging_id="message_1",
        delegation_id="delegation_1",
        orchestration_id="orchestration_1",
        persistence_id="persistence_1",
    )
    return platform


class TestConfigurationValidation:
    def test_valid(self) -> None:
        assert validate_platform_configuration(make_config()).valid

    def test_null(self) -> None:
        assert not validate_platform_configuration(None).valid

    def test_invalid_runtime_reference(self) -> None:
        config = replace(make_config(), enabled_runtimes=("session_1",))
        result = validate_platform_configuration(config)
        assert any(i.code == "invalid_configuration_reference" for i in result.issues)

    def test_invalid_adapter_reference(self) -> None:
        config = replace(make_config(), enabled_adapters=("runtime_1",))
        result = validate_platform_configuration(config)
        assert any(i.code == "invalid_configuration_reference" for i in result.issues)

    def test_duplicate_reference(self) -> None:
        config = replace(make_config(), available_providers=("provider_1", "provider_1"))
        result = validate_platform_configuration(config)
        assert any(i.code == "duplicate_configuration_reference" for i in result.issues)


class TestCompositionValidation:
    def test_valid(self) -> None:
        composition = PlatformComposition(
            runtime_id="runtime_1",
            messaging_id="message_1",
            delegation_id="delegation_1",
            orchestration_id="orchestration_1",
            persistence_id="persistence_1",
        )
        assert validate_platform_composition(composition).valid

    def test_null(self) -> None:
        assert not validate_platform_composition(None).valid

    def test_invalid_runtime(self) -> None:
        composition = PlatformComposition(runtime_id="session_1")
        result = validate_platform_composition(composition)
        assert any(i.code == "invalid_runtime" for i in result.issues)

    def test_invalid_messaging(self) -> None:
        composition = PlatformComposition(messaging_id="runtime_1")
        result = validate_platform_composition(composition)
        assert any(i.code == "invalid_messaging" for i in result.issues)

    def test_invalid_delegation(self) -> None:
        composition = PlatformComposition(delegation_id="runtime_1")
        result = validate_platform_composition(composition)
        assert any(i.code == "invalid_delegation" for i in result.issues)

    def test_invalid_orchestration(self) -> None:
        composition = PlatformComposition(orchestration_id="runtime_1")
        result = validate_platform_composition(composition)
        assert any(i.code == "invalid_orchestration" for i in result.issues)

    def test_invalid_persistence(self) -> None:
        composition = PlatformComposition(persistence_id="runtime_1")
        result = validate_platform_composition(composition)
        assert any(i.code == "invalid_persistence" for i in result.issues)


class TestRegistryValidation:
    def test_valid(self) -> None:
        assert validate_platform_registry(make_registry()).valid

    def test_null(self) -> None:
        assert not validate_platform_registry(None).valid

    def test_invalid_application(self) -> None:
        registry = replace(make_registry(), applications=("runtime_1",))
        result = validate_platform_registry(registry)
        assert any(i.code == "invalid_registration" for i in result.issues)

    def test_duplicate_registration(self) -> None:
        registry = replace(make_registry(), runtimes=("runtime_1", "runtime_1"))
        result = validate_platform_registry(registry)
        assert any(i.code == "duplicate_registration" for i in result.issues)


class TestSummaryValidation:
    def test_valid(self) -> None:
        assert validate_platform_summary(None).valid

    def test_negative_count_raises_at_construction(self) -> None:
        from erie.platform.models import PlatformSummary

        with pytest.raises(ValueError, match="non-negative"):
            PlatformSummary(adapter_count=-1)


class TestIdentityValidation:
    def test_valid_identity(self) -> None:
        from erie.platform.identity import platform_identity

        assert validate_platform_identity(platform_identity("erie")).valid

    def test_null(self) -> None:
        assert not validate_platform_identity(None).valid

    def test_wrong_prefix(self) -> None:
        identity = PlatformIdentity("runtime_x", "erie")
        result = validate_platform_identity(identity)
        assert any(i.code == "invalid_platform_id" for i in result.issues)

    def test_missing_name(self) -> None:
        identity = PlatformIdentity("platform_x", "")
        result = validate_platform_identity(identity)
        assert any(i.code == "missing_platform_name" for i in result.issues)

    def test_id_mismatch(self) -> None:
        identity = PlatformIdentity("platform_wrong", "erie")
        result = validate_platform_identity(identity)
        assert any(i.code == "platform_id_mismatch" for i in result.issues)


class TestPlatformValidation:
    def test_valid(self) -> None:
        result = validate_platform(make_platform())  # type: ignore[arg-type]
        assert isinstance(result, ValidationResult)
        assert result.valid

    def test_null(self) -> None:
        assert not validate_platform(None).valid

    def test_id_mismatch(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        result = validate_platform(replace(platform, platform_id="platform_wrong"))
        assert any(i.code == "platform_id_mismatch" for i in result.issues)

    def test_bad_engine_reference(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        result = validate_platform(replace(platform, engine_id="runtime_1"))
        assert any(i.code == "invalid_engine" for i in result.issues)

    def test_missing_platform_name(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        result = validate_platform(replace(platform, platform_name=""))
        assert any(i.code == "missing_platform_name" for i in result.issues)

    def test_enabled_runtime_unregistered(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        config = replace(platform.config, enabled_runtimes=("runtime_9",))
        result = validate_platform(replace(platform, config=config))
        assert any(i.code == "enabled_runtime_unregistered" for i in result.issues)

    def test_enabled_adapter_unregistered(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        config = replace(platform.config, enabled_adapters=("adapter_9",))
        result = validate_platform(replace(platform, config=config))
        assert any(i.code == "enabled_adapter_unregistered" for i in result.issues)

    def test_registered_application_unregistered(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        config = replace(
            platform.config,
            registered_applications=("application_9",),
        )
        result = validate_platform(replace(platform, config=config))
        assert any(
            i.code == "registered_application_unregistered" for i in result.issues
        )

    def test_available_provider_unregistered(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        config = replace(platform.config, available_providers=("provider_9",))
        result = validate_platform(replace(platform, config=config))
        assert any(i.code == "available_provider_unregistered" for i in result.issues)

    def test_summary_inconsistency(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        stale = replace(platform.summary, application_count=999)
        result = validate_platform(replace(platform, summary=stale))
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_canonical_id_reproducible(self) -> None:
        platform = make_platform()  # type: ignore[assignment]
        assert platform.platform_id == canonical_platform_id("erie")
