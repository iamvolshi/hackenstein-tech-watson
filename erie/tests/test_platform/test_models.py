"""Tests for platform models — immutability, bounds, defaults."""

from __future__ import annotations

import pytest

from erie.platform.models import (
    Platform,
    PlatformComposition,
    PlatformConfiguration,
    PlatformRegistry,
    PlatformSummary,
)


class TestPlatformConfiguration:
    def test_defaults(self) -> None:
        config = PlatformConfiguration()
        assert config.enabled_runtimes == ()
        assert config.enabled_adapters == ()
        assert config.registered_applications == ()
        assert config.available_providers == ()
        assert config.description == ""

    def test_immutable(self) -> None:
        config = PlatformConfiguration(enabled_runtimes=("runtime_1",))
        with pytest.raises(AttributeError):
            config.enabled_runtimes = ()  # type: ignore[misc]


class TestPlatformComposition:
    def test_defaults(self) -> None:
        composition = PlatformComposition()
        assert composition.runtime_id is None
        assert composition.messaging_id is None
        assert composition.delegation_id is None
        assert composition.orchestration_id is None
        assert composition.persistence_id is None

    def test_immutable(self) -> None:
        composition = PlatformComposition(runtime_id="runtime_1")
        with pytest.raises(AttributeError):
            composition.runtime_id = None  # type: ignore[misc]


class TestPlatformRegistry:
    def test_defaults(self) -> None:
        registry = PlatformRegistry()
        assert registry.applications == ()
        assert registry.adapters == ()
        assert registry.providers == ()
        assert registry.runtimes == ()


class TestPlatformSummary:
    def test_defaults(self) -> None:
        summary = PlatformSummary()
        assert summary.application_count == 0
        assert summary.runtime_count == 0

    def test_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            PlatformSummary(runtime_count=-1)


class TestPlatformAggregate:
    def test_defaults(self) -> None:
        platform = Platform("platform_x", "erie")
        assert platform.engine_id is None
        assert isinstance(platform.config, PlatformConfiguration)
        assert isinstance(platform.composition, PlatformComposition)
        assert isinstance(platform.registry, PlatformRegistry)

    def test_immutable(self) -> None:
        platform = Platform("platform_x", "erie")
        with pytest.raises(AttributeError):
            platform.platform_name = "other"  # type: ignore[misc]

    def test_str_is_id(self) -> None:
        platform = Platform("platform_x", "erie")
        assert str(platform) == "platform_x"
