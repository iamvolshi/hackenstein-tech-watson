"""Tests for platform lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import PlatformCompositionError
from erie.platform.identity import canonical_platform_id
from erie.platform.lifecycle import (
    compose_services,
    create_platform,
    derive_summary,
    register_adapter,
    register_application,
    register_provider,
    register_runtime,
    validate,
)
from erie.platform.validation import validate_platform


class TestCreatePlatform:
    def test_creates_deterministic(self) -> None:
        platform = create_platform("erie")
        assert platform.platform_id == canonical_platform_id("erie")
        assert platform.engine_id is None
        assert platform.registry.runtimes == ()
        assert platform.summary.runtime_count == 0

    def test_requires_name(self) -> None:
        with pytest.raises(PlatformCompositionError, match="name"):
            create_platform("")

    def test_optional_engine(self) -> None:
        platform = create_platform("erie", engine_id="engine_1")
        assert platform.engine_id == "engine_1"

    def test_rejects_bad_engine(self) -> None:
        with pytest.raises(PlatformCompositionError, match="engine"):
            create_platform("erie", engine_id="runtime_1")

    def test_same_inputs_same_id(self) -> None:
        a = create_platform("erie")
        b = create_platform("erie")
        assert a.platform_id == b.platform_id
        assert a == b

    def test_schema_version_two_validation(self) -> None:
        platform = create_platform("erie", schema_version=2)
        assert platform.schema_version == 2
        assert platform.platform_id != create_platform("erie").platform_id
        assert validate_platform(platform).valid


class TestRegisterRuntime:
    def test_registers_and_enables(self) -> None:
        platform = create_platform("erie")
        platform = register_runtime(platform, "runtime_1")
        assert platform.registry.runtimes == ("runtime_1",)
        assert platform.config.enabled_runtimes == ("runtime_1",)
        assert platform.summary.runtime_count == 1

    def test_idempotent(self) -> None:
        platform = create_platform("erie")
        platform = register_runtime(platform, "runtime_1")
        platform = register_runtime(platform, "runtime_1")
        assert platform.registry.runtimes == ("runtime_1",)

    def test_rejects_bad_reference(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="runtime"):
            register_runtime(platform, "application_1")

    def test_original_unchanged(self) -> None:
        platform = create_platform("erie")
        _ = register_runtime(platform, "runtime_1")
        assert platform.registry.runtimes == ()


class TestRegisterApplication:
    def test_registers(self) -> None:
        platform = create_platform("erie")
        platform = register_application(platform, "application_1")
        assert platform.registry.applications == ("application_1",)
        assert platform.config.registered_applications == ("application_1",)
        assert platform.summary.application_count == 1

    def test_rejects_bad_reference(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="application"):
            register_application(platform, "adapter_1")


class TestRegisterAdapter:
    def test_registers_and_enables(self) -> None:
        platform = create_platform("erie")
        platform = register_adapter(platform, "adapter_1")
        assert platform.registry.adapters == ("adapter_1",)
        assert platform.config.enabled_adapters == ("adapter_1",)
        assert platform.summary.adapter_count == 1

    def test_rejects_bad_reference(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="adapter"):
            register_adapter(platform, "provider_1")


class TestRegisterProvider:
    def test_registers_and_available(self) -> None:
        platform = create_platform("erie")
        platform = register_provider(platform, "provider_1")
        assert platform.registry.providers == ("provider_1",)
        assert platform.config.available_providers == ("provider_1",)
        assert platform.summary.provider_count == 1

    def test_rejects_bad_reference(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="provider"):
            register_provider(platform, "runtime_1")


class TestComposeServices:
    def test_composes(self) -> None:
        platform = create_platform("erie")
        platform = compose_services(
            platform,
            runtime_id="runtime_1",
            messaging_id="message_1",
            delegation_id="delegation_1",
            orchestration_id="orchestration_1",
            persistence_id="persistence_1",
        )
        assert platform.composition.runtime_id == "runtime_1"
        assert platform.composition.messaging_id == "message_1"
        assert platform.composition.persistence_id == "persistence_1"

    def test_rejects_bad_runtime(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="runtime"):
            compose_services(platform, runtime_id="session_1")

    def test_rejects_bad_persistence(self) -> None:
        platform = create_platform("erie")
        with pytest.raises(PlatformCompositionError, match="persistence"):
            compose_services(platform, persistence_id="message_1")

    def test_replaces_composition(self) -> None:
        platform = create_platform("erie")
        platform = compose_services(platform, runtime_id="runtime_1")
        platform = compose_services(platform, runtime_id="runtime_2")
        assert platform.composition.runtime_id == "runtime_2"


class TestDeriveSummaryAndValidate:
    def test_derive_summary(self) -> None:
        platform = create_platform("erie")
        platform = register_application(platform, "application_1")
        platform = register_runtime(platform, "runtime_1")
        summary = derive_summary(platform)
        assert summary == platform.summary
        assert summary.application_count == 1
        assert summary.runtime_count == 1

    def test_validate_wrapper(self) -> None:
        platform = create_platform("erie")
        assert validate(platform).valid
        assert validate(None).valid is False
        assert validate(platform.config).valid
        assert validate(platform.composition).valid
        assert validate(platform.registry).valid


class TestNoSideEffects:
    def test_pure_operations_do_not_mutate(self) -> None:
        platform = create_platform("erie")
        before = platform.registry
        p2 = register_runtime(platform, "runtime_1")
        p3 = register_application(platform, "application_1")
        assert platform.registry == before
        assert platform.summary.runtime_count == 0
        assert p2.summary.runtime_count == 1
        assert p3.summary.application_count == 1
