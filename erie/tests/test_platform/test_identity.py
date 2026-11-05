"""Tests for platform identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import PlatformIdentityError
from erie.platform.identity import (
    ADAPTER_PREFIX,
    APPLICATION_PREFIX,
    DELEGATION_PREFIX,
    ENGINE_PREFIX,
    MESSAGING_PREFIX,
    ORCHESTRATION_PREFIX,
    PERSISTENCE_PREFIX,
    PLATFORM_PREFIX,
    PROVIDER_PREFIX,
    RUNTIME_PREFIX,
    canonical_platform_id,
    is_adapter_id,
    is_application_id,
    is_delegation_id,
    is_engine_id,
    is_messaging_id,
    is_orchestration_id,
    is_persistence_id,
    is_platform_id,
    is_provider_id,
    is_runtime_id,
    normalize_platform_name,
    platform_identity,
)
from erie.platform.models import PlatformIdentity
from erie.platform.validation import validate_platform_identity


class TestIsPlatformId:
    def test_valid_prefix(self) -> None:
        assert is_platform_id("platform_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_platform_id("runtime_abc")
        assert not is_platform_id("")
        assert not is_platform_id(None)


class TestReferencePrefixes:
    def test_engine(self) -> None:
        assert is_engine_id("engine_1")
        assert not is_engine_id("runtime_1")

    def test_runtime(self) -> None:
        assert is_runtime_id("runtime_1")
        assert not is_runtime_id("engine_1")

    def test_messaging(self) -> None:
        assert is_messaging_id("message_1")
        assert not is_messaging_id("runtime_1")

    def test_delegation(self) -> None:
        assert is_delegation_id("delegation_1")
        assert not is_messaging_id("delegation_1")

    def test_orchestration(self) -> None:
        assert is_orchestration_id("orchestration_1")
        assert not is_delegation_id("orchestration_1")

    def test_persistence(self) -> None:
        assert is_persistence_id("persistence_1")
        assert not is_orchestration_id("persistence_1")

    def test_application(self) -> None:
        assert is_application_id("application_1")
        assert not is_adapter_id("application_1")

    def test_adapter(self) -> None:
        assert is_adapter_id("adapter_1")
        assert not is_provider_id("adapter_1")

    def test_provider(self) -> None:
        assert is_provider_id("provider_1")
        assert not is_application_id("provider_1")

    def test_prefixes(self) -> None:
        assert PLATFORM_PREFIX == "platform_"
        assert ENGINE_PREFIX == "engine_"
        assert RUNTIME_PREFIX == "runtime_"
        assert MESSAGING_PREFIX == "message_"
        assert DELEGATION_PREFIX == "delegation_"
        assert ORCHESTRATION_PREFIX == "orchestration_"
        assert PERSISTENCE_PREFIX == "persistence_"
        assert APPLICATION_PREFIX == "application_"
        assert ADAPTER_PREFIX == "adapter_"
        assert PROVIDER_PREFIX == "provider_"


class TestNormalize:
    def test_strips(self) -> None:
        assert normalize_platform_name("  erie  ") == "erie"

    def test_empty(self) -> None:
        assert normalize_platform_name(None) == ""
        assert normalize_platform_name("") == ""


class TestCanonicalPlatformId:
    def test_deterministic(self) -> None:
        assert canonical_platform_id("erie") == canonical_platform_id("erie")

    def test_different_names_differ(self) -> None:
        assert canonical_platform_id("erie") != canonical_platform_id("erie-x")

    def test_prefix(self) -> None:
        assert canonical_platform_id("erie").startswith(PLATFORM_PREFIX)

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(PlatformIdentityError, match="required"):
            canonical_platform_id("")


class TestPlatformIdentity:
    def test_bundle_fields(self) -> None:
        identity = platform_identity("erie")
        assert isinstance(identity, PlatformIdentity)
        assert identity.platform_name == "erie"
        assert identity.platform_id == canonical_platform_id("erie")

    def test_reproducible(self) -> None:
        assert platform_identity("erie") == platform_identity("erie")

    def test_identity_bundle_validates(self) -> None:
        identity = platform_identity("erie")
        assert validate_platform_identity(identity).valid
