"""Tests for the Adapter Registry — the first executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import (
    DuplicateAdapterError,
    InvalidAdapterError,
    PlatformError,
    UnknownAdapterError,
)
from erie.platform.registry import AdapterRegistration, AdapterRegistry, AdapterType


def make_registration(
    adapter_id: str,
    adapter_type: AdapterType = AdapterType.STORAGE,
    adapter_name: str = "test",
    version: str = "1.0.0",
    capabilities: tuple[str, ...] = (),
    metadata: dict[str, object] | None = None,
) -> AdapterRegistration:
    return AdapterRegistration(
        adapter_id=adapter_id,
        adapter_type=adapter_type,
        adapter_name=adapter_name,
        version=version,
        capabilities=capabilities,
        metadata=metadata or {},
    )


class TestRegistration:
    def test_registration_is_immutable(self) -> None:
        registration = make_registration("adapter_1")
        with pytest.raises(AttributeError):
            registration.adapter_name = "renamed"  # type: ignore[misc]

    def test_defaults(self) -> None:
        registration = AdapterRegistration(
            adapter_id="adapter_1",
            adapter_type=AdapterType.MESSAGING,
            adapter_name="mail",
            version="2.0.0",
        )
        assert registration.capabilities == ()
        assert registration.metadata == {}

    def test_adapter_type_is_extensible_enum(self) -> None:
        assert len(list(AdapterType)) == 7
        assert AdapterType.STORAGE.value == "storage"
        assert AdapterType.CUSTOM.value == "custom"


class TestRegister:
    def test_register_adds(self) -> None:
        registry = AdapterRegistry()
        registration = make_registration("adapter_1")
        stored = registry.register(registration)
        assert stored == registration
        assert registry.contains("adapter_1")
        assert registry.get("adapter_1") == registration

    def test_register_different_ids_allowed(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        registry.register(make_registration("adapter_2"))
        assert len(registry.list()) == 2

    def test_duplicate_raises(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        with pytest.raises(DuplicateAdapterError, match="already registered"):
            registry.register(make_registration("adapter_1"))

    def test_duplicate_is_platform_error(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        with pytest.raises(PlatformError):
            registry.register(make_registration("adapter_1"))

    def test_can_reuse_id_after_unregister(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        registry.unregister("adapter_1")
        registry.register(make_registration("adapter_1"))
        assert registry.contains("adapter_1")

    def test_accepts_type_value_string(self) -> None:
        registry = AdapterRegistry()
        registration = AdapterRegistration(
            adapter_id="adapter_1",
            adapter_type=AdapterType.STORAGE,
            adapter_name="store",
            version="1.0.0",
        )
        registry.register(registration)
        assert registry.get("adapter_1").adapter_type is AdapterType.STORAGE


class TestReplace:
    def test_replace_changes_fields(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1", version="1.0.0"))
        replaced = registry.replace(
            make_registration("adapter_1", version="2.0.0")
        )
        assert replaced.version == "2.0.0"
        assert registry.get("adapter_1").version == "2.0.0"
        assert len(registry.list()) == 1

    def test_replace_preserves_order(self) -> None:
        registry = AdapterRegistry()
        registry.register(
            make_registration("adapter_b", AdapterType.RUNTIME, "zeta", "1.0.0")
        )
        registry.register(
            make_registration("adapter_a", AdapterType.RUNTIME, "alpha", "1.0.0")
        )
        registry.replace(
            make_registration("adapter_a", AdapterType.RUNTIME, "alpha", "9.0.0")
        )
        ordered = [r.adapter_id for r in registry.list()]
        assert ordered == ["adapter_a", "adapter_b"]

    def test_replace_unknown_raises(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(UnknownAdapterError, match="not registered"):
            registry.replace(make_registration("adapter_missing"))


class TestUnregister:
    def test_unregister_removes_and_returns(self) -> None:
        registry = AdapterRegistry()
        registration = make_registration("adapter_1")
        registry.register(registration)
        removed = registry.unregister("adapter_1")
        assert removed == registration
        assert not registry.contains("adapter_1")
        assert registry.list() == ()

    def test_unregister_unknown_raises(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(UnknownAdapterError, match="not registered"):
            registry.unregister("adapter_missing")


class TestLookup:
    def test_contains(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        assert registry.contains("adapter_1")
        assert not registry.contains("adapter_other")

    def test_get_unknown_raises(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(UnknownAdapterError, match="not registered"):
            registry.get("adapter_missing")

    def test_get_unknown_is_platform_error(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(PlatformError):
            registry.get("adapter_missing")


class TestList:
    def test_empty(self) -> None:
        assert AdapterRegistry().list() == ()

    def test_sorted_by_type_then_name_then_version(self) -> None:
        registry = AdapterRegistry()
        registry.register(
            make_registration("a", AdapterType.RUNTIME, "zeta", "1.0.0")
        )
        registry.register(
            make_registration("b", AdapterType.MESSAGING, "alpha", "1.0.0")
        )
        registry.register(
            make_registration("c", AdapterType.RUNTIME, "alpha", "2.0.0")
        )
        registry.register(
            make_registration("d", AdapterType.RUNTIME, "alpha", "1.0.0")
        )
        ordered = [(r.adapter_type, r.adapter_name, r.version) for r in registry.list()]
        assert ordered == [
            (AdapterType.MESSAGING, "alpha", "1.0.0"),
            (AdapterType.RUNTIME, "alpha", "1.0.0"),
            (AdapterType.RUNTIME, "alpha", "2.0.0"),
            (AdapterType.RUNTIME, "zeta", "1.0.0"),
        ]

    def test_order_independent_of_insertion(self) -> None:
        def build(order: list[str]) -> tuple[str, ...]:
            registry = AdapterRegistry()
            for adapter_id in order:
                registry.register(
                    make_registration(adapter_id, AdapterType.RUNTIME, "x", "1.0.0")
                )
            return tuple(r.adapter_id for r in registry.list())

        assert build(["a", "b", "c"]) == build(["c", "b", "a"]) == ("a", "b", "c")

    def test_name_case_insensitive_order(self) -> None:
        registry = AdapterRegistry()
        registry.register(
            make_registration("a", AdapterType.RUNTIME, "Zeta", "1.0.0")
        )
        registry.register(
            make_registration("b", AdapterType.RUNTIME, "alpha", "1.0.0")
        )
        ordered = [r.adapter_id for r in registry.list()]
        assert ordered == ["b", "a"]


class TestListByType:
    def test_filters_and_sorts(self) -> None:
        registry = AdapterRegistry()
        registry.register(
            make_registration("a", AdapterType.STORAGE, "disk", "1.0.0")
        )
        registry.register(
            make_registration("b", AdapterType.MESSAGING, "mail", "1.0.0")
        )
        registry.register(
            make_registration("c", AdapterType.STORAGE, "disk", "2.0.0")
        )
        storage = registry.list_by_type(AdapterType.STORAGE)
        assert [r.adapter_id for r in storage] == ["a", "c"]

    def test_no_matches_returns_empty(self) -> None:
        registry = AdapterRegistry()
        registry.register(
            make_registration("a", AdapterType.STORAGE, "disk", "1.0.0")
        )
        assert registry.list_by_type(AdapterType.PROVIDER) == ()

    def test_invalid_type_raises(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(InvalidAdapterError, match="adapter_type"):
            registry.list_by_type("bogus")  # type: ignore[arg-type]


class TestClear:
    def test_clear_removes_everything(self) -> None:
        registry = AdapterRegistry()
        registry.register(make_registration("adapter_1"))
        registry.register(make_registration("adapter_2"))
        registry.clear()
        assert registry.list() == ()
        assert not registry.contains("adapter_1")


class TestValidation:
    def test_requires_adapter_id(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(InvalidAdapterError, match="adapter_id"):
            registry.register(make_registration(""))

    def test_requires_adapter_name(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(InvalidAdapterError, match="adapter_name"):
            registry.register(make_registration("adapter_1", adapter_name=""))

    def test_requires_version(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(InvalidAdapterError, match="version"):
            registry.register(make_registration("adapter_1", version="   "))

    def test_invalid_type_raises(self) -> None:
        registry = AdapterRegistry()
        registration = AdapterRegistration(
            adapter_id="adapter_1",
            adapter_type=AdapterType.STORAGE,
            adapter_name="store",
            version="1.0.0",
        )
        registry.register(registration)
        with pytest.raises(InvalidAdapterError, match="adapter_type"):
            registry.register(
                AdapterRegistration(
                    adapter_id="adapter_2",
                    adapter_type="bogus",  # type: ignore[arg-type]
                    adapter_name="store",
                    version="1.0.0",
                )
            )

    def test_invalid_adapter_is_platform_error(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(PlatformError):
            registry.register(make_registration(""))
