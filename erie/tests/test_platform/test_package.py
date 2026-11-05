"""Tests for the platform package — exports and integration."""

from __future__ import annotations

import erie.platform as platform_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(platform_pkg, "PlatformIdentity")
        assert hasattr(platform_pkg, "canonical_platform_id")
        assert hasattr(platform_pkg, "platform_identity")
        assert hasattr(platform_pkg, "is_platform_id")
        assert hasattr(platform_pkg, "is_engine_id")
        assert hasattr(platform_pkg, "is_runtime_id")
        assert hasattr(platform_pkg, "is_application_id")
        assert hasattr(platform_pkg, "is_adapter_id")
        assert hasattr(platform_pkg, "PLATFORM_PREFIX")
        assert hasattr(platform_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(platform_pkg, "Platform")
        assert hasattr(platform_pkg, "PlatformConfiguration")
        assert hasattr(platform_pkg, "PlatformComposition")
        assert hasattr(platform_pkg, "PlatformRegistry")
        assert hasattr(platform_pkg, "PlatformSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(platform_pkg, "create_platform")
        assert hasattr(platform_pkg, "create_identity")
        assert hasattr(platform_pkg, "register_runtime")
        assert hasattr(platform_pkg, "register_application")
        assert hasattr(platform_pkg, "register_adapter")
        assert hasattr(platform_pkg, "register_provider")
        assert hasattr(platform_pkg, "compose_services")
        assert hasattr(platform_pkg, "derive_summary")
        assert hasattr(platform_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(platform_pkg, "ValidationIssue")
        assert hasattr(platform_pkg, "ValidationResult")
        assert hasattr(platform_pkg, "validate_platform")
        assert hasattr(platform_pkg, "validate_platform_configuration")
        assert hasattr(platform_pkg, "validate_platform_composition")
        assert hasattr(platform_pkg, "validate_platform_registry")

    def test_contract_exports(self) -> None:
        assert hasattr(platform_pkg, "PlatformRegistry")
        assert hasattr(platform_pkg, "PlatformRepository")
        assert hasattr(platform_pkg, "PlatformValidator")
        assert hasattr(platform_pkg, "PlatformIdentityProvider")
        assert hasattr(platform_pkg, "create_platform_for_name")
        assert hasattr(platform_pkg, "get_platform")
        assert hasattr(platform_pkg, "upsert_platform")

    def test_exception_exports(self) -> None:
        assert hasattr(platform_pkg, "PlatformError")
        assert hasattr(platform_pkg, "PlatformValidationError")
        assert hasattr(platform_pkg, "PlatformIdentityError")
        assert hasattr(platform_pkg, "PlatformCompositionError")
        assert hasattr(platform_pkg, "PlatformNotFoundError")


class TestIntegration:
    def test_full_platform_flow(self) -> None:
        from erie.persistence import create_persistence
        from erie.platform import (
            compose_services,
            create_platform,
            derive_summary,
            register_adapter,
            register_application,
            register_provider,
            register_runtime,
            validate,
        )
        from erie.runtime import create_runtime

        # Runtime objects the platform will compose.
        runtime = create_runtime("session_1")
        persistence = create_persistence(runtime.runtime_id)

        platform = create_platform("erie", engine_id="engine_1")
        platform = register_runtime(platform, runtime.runtime_id)
        platform = register_application(platform, "application_1")
        platform = register_adapter(platform, "adapter_1")
        platform = register_provider(platform, "provider_1")
        platform = compose_services(
            platform,
            runtime_id=runtime.runtime_id,
            persistence_id=persistence.persistence_id,
            orchestration_id="orchestration_1",
        )

        assert validate(platform).valid
        assert platform.summary.runtime_count == 1
        assert platform.summary.application_count == 1
        assert platform.summary.adapter_count == 1
        assert platform.summary.provider_count == 1
        assert platform.composition.runtime_id == runtime.runtime_id

        summary = derive_summary(platform)
        assert summary == platform.summary

        # Platform composes only — nothing is instantiated or executed.
        assert runtime.state.value == "initializing"
        assert persistence.persistence_id.startswith("persistence_")
        assert platform.engine_id == "engine_1"
