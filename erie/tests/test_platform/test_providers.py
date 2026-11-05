"""Tests for the Provider Registry — the third executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import (
    DuplicateProviderError,
    PlatformError,
    PlatformValidationError,
    ProviderResolutionError,
    UnknownProviderError,
)
from erie.platform.providers import (
    ProviderCapability,
    ProviderRegistration,
    ProviderRegistry,
    ProviderSelection,
    ProviderSummary,
    ProviderType,
)


def make(
    provider_id: str,
    name: str = "test",
    provider_type: str = "llm",
    version: str = "1.0.0",
    capabilities: tuple[str, ...] = ("chat",),
    priority: int = 0,
    metadata: dict[str, object] | None = None,
) -> ProviderRegistration:
    return ProviderRegistration(
        provider_id=provider_id,
        provider_name=name,
        provider_type=provider_type,
        version=version,
        capabilities=tuple(ProviderCapability(capability) for capability in capabilities),
        priority=priority,
        metadata=metadata or {},
    )


class TestProviderTypes:
    def test_builtins(self) -> None:
        assert ProviderType.LLM.value == "llm"
        assert ProviderType.CUSTOM.value == "custom"
        assert len(list(ProviderType)) == 6

    def test_register_custom_type(self) -> None:
        registry = ProviderRegistry()
        assert registry.register_provider_type("vector_db") == "vector_db"
        assert registry.is_known_type("vector_db")
        assert not registry.is_known_type("unknown")

    def test_builtin_type_idempotent(self) -> None:
        registry = ProviderRegistry()
        assert registry.register_provider_type("llm") == "llm"
        assert registry.is_known_type("llm")

    def test_known_types_sorted(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider_type("zzz")
        registry.register_provider_type("aaa")
        types = registry.known_types()
        assert types[0] == "aaa"
        assert types[-1] == "zzz"
        assert "llm" in types and "custom" in types

    def test_empty_type_rejected(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformValidationError, match="provider_type"):
            registry.register_provider_type("   ")


class TestRegistration:
    def test_register_adds(self) -> None:
        registry = ProviderRegistry()
        registration = make("provider_1")
        stored = registry.register_provider(registration)
        assert stored == registration
        assert registry.contains_provider("provider_1")
        assert registry.get_provider("provider_1") == registration

    def test_duplicate_raises(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("provider_1"))
        with pytest.raises(DuplicateProviderError, match="already registered"):
            registry.register_provider(make("provider_1"))

    def test_duplicate_is_platform_error(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("provider_1"))
        with pytest.raises(PlatformError):
            registry.register_provider(make("provider_1"))

    def test_register_with_custom_type(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider_type("vector_db")
        registration = make("provider_1", provider_type="vector_db")
        stored = registry.register_provider(registration)
        assert stored.provider_type == "vector_db"

    def test_unknown_type_rejected(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformValidationError, match="unknown provider_type"):
            registry.register_provider(make("provider_1", provider_type="bogus"))

    def test_required_fields(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformValidationError, match="provider_id"):
            registry.register_provider(make(""))
        with pytest.raises(PlatformValidationError, match="provider_name"):
            registry.register_provider(make("provider_1", name="   "))
        with pytest.raises(PlatformValidationError, match="version"):
            registry.register_provider(make("provider_1", version=""))

    def test_can_reuse_id_after_unregister(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("provider_1"))
        registry.unregister_provider("provider_1")
        registry.register_provider(make("provider_1"))
        assert registry.contains_provider("provider_1")


class TestUnregister:
    def test_unregister_removes_and_returns(self) -> None:
        registry = ProviderRegistry()
        registration = make("provider_1")
        registry.register_provider(registration)
        removed = registry.unregister_provider("provider_1")
        assert removed == registration
        assert not registry.contains_provider("provider_1")

    def test_unregister_unknown_raises(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(UnknownProviderError, match="not registered"):
            registry.unregister_provider("provider_missing")


class TestLookup:
    def test_get_unknown_raises(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(UnknownProviderError, match="not registered"):
            registry.get_provider("provider_missing")

    def test_get_unknown_is_platform_error(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformError):
            registry.get_provider("provider_missing")


class TestListing:
    def test_list_empty(self) -> None:
        assert ProviderRegistry().list_providers() == ()

    def test_list_sorted_deterministic(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", provider_type="storage", name="zeta", version="1.0.0")
        )
        registry.register_provider(
            make("b", provider_type="llm", name="alpha", version="2.0.0")
        )
        registry.register_provider(
            make("c", provider_type="llm", name="alpha", version="1.0.0")
        )
        ordered = [(p.provider_type, p.provider_name, p.version) for p in registry.list_providers()]
        assert ordered == [
            ("llm", "alpha", "1.0.0"),
            ("llm", "alpha", "2.0.0"),
            ("storage", "zeta", "1.0.0"),
        ]

    def test_list_insertion_order_independent(self) -> None:
        def build(order: list[str]) -> tuple[str, ...]:
            registry = ProviderRegistry()
            for provider_id in order:
                registry.register_provider(make(provider_id))
            return tuple(p.provider_id for p in registry.list_providers())

        assert build(["a", "b", "c"]) == build(["c", "b", "a"]) == ("a", "b", "c")

    def test_list_by_type_filters_and_sorts(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", provider_type="llm", name="gamma", version="1.0.0")
        )
        registry.register_provider(
            make("b", provider_type="llm", name="alpha", version="2.0.0")
        )
        registry.register_provider(
            make("c", provider_type="storage", name="alpha", version="1.0.0")
        )
        llm = registry.list_by_type("llm")
        assert [p.provider_id for p in llm] == ["b", "a"]

    def test_list_by_type_unknown_is_empty(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("a"))
        assert registry.list_by_type("bogus") == ()


class TestCapabilities:
    def test_multiple_capabilities(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", capabilities=("chat_completion", "reasoning"))
        )
        assert len(registry.providers_for_capability("chat_completion")) == 1
        assert len(registry.providers_for_capability("reasoning")) == 1

    def test_filtering_sorted_by_resolution(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("low", capabilities=("chat",), priority=1, name="beta")
        )
        registry.register_provider(
            make("high", capabilities=("chat",), priority=5, name="alpha")
        )
        registry.register_provider(
            make("none", capabilities=("other",))
        )
        matches = registry.providers_for_capability("chat")
        assert [p.provider_id for p in matches] == ["high", "low"]

    def test_query_accepts_capability_object(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("a", capabilities=("chat",)))
        assert len(registry.providers_for_capability(ProviderCapability("chat"))) == 1

    def test_duplicate_capability_rejected(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformValidationError, match="duplicate"):
            registry.register_provider(make("a", capabilities=("chat", "chat")))

    def test_empty_capabilities_rejected(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformValidationError, match="capability"):
            registry.register_provider(make("a", capabilities=()))


class TestResolution:
    def test_highest_priority_wins(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("low", capabilities=("chat",), priority=1)
        )
        registry.register_provider(
            make("high", capabilities=("chat",), priority=10)
        )
        selection = registry.resolve_provider("chat")
        assert selection.provider.provider_id == "high"
        assert selection.capability == "chat"

    def test_tie_break_by_name(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", name="beta", capabilities=("chat",), priority=5)
        )
        registry.register_provider(
            make("b", name="alpha", capabilities=("chat",), priority=5)
        )
        assert registry.resolve_provider("chat").provider.provider_id == "b"

    def test_tie_break_by_version(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", name="n", version="2.0.0", capabilities=("chat",), priority=5)
        )
        registry.register_provider(
            make("b", name="n", version="1.0.0", capabilities=("chat",), priority=5)
        )
        assert registry.resolve_provider("chat").provider.provider_id == "b"

    def test_tie_break_by_id(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("zz", name="n", version="1.0.0", capabilities=("chat",), priority=5)
        )
        registry.register_provider(
            make("aa", name="n", version="1.0.0", capabilities=("chat",), priority=5)
        )
        assert registry.resolve_provider("chat").provider.provider_id == "aa"

    def test_resolution_insertion_order_independent(self) -> None:
        def build(order: list[str]) -> str:
            registry = ProviderRegistry()
            for provider_id in order:
                registry.register_provider(
                    make(provider_id, name="n", version="1.0.0", capabilities=("chat",))
                )
            return registry.resolve_provider("chat").provider.provider_id

        assert build(["a", "b", "c"]) == build(["c", "b", "a"])

    def test_no_provider_raises(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("a", capabilities=("chat",)))
        with pytest.raises(ProviderResolutionError, match="unavailable"):
            registry.resolve_provider("unavailable")

    def test_no_provider_is_platform_error(self) -> None:
        registry = ProviderRegistry()
        with pytest.raises(PlatformError):
            registry.resolve_provider("unavailable")

    def test_selection_is_immutable(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(make("a", capabilities=("chat",)))
        selection = registry.resolve_provider("chat")
        assert isinstance(selection, ProviderSelection)
        assert selection.capability == "chat"
        with pytest.raises(AttributeError):
            selection.provider = make("b")  # type: ignore[misc]


class TestSummary:
    def test_empty_summary(self) -> None:
        summary = ProviderRegistry().summary()
        assert summary == ProviderSummary(0, 0, 0)

    def test_counts(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("a", provider_type="llm", capabilities=("chat", "reasoning"))
        )
        registry.register_provider(
            make("b", provider_type="storage", capabilities=("chat", "doc"))
        )
        summary = registry.summary()
        assert summary.provider_count == 2
        assert summary.capability_count == 3
        assert summary.type_count == 2


class TestClear:
    def test_clear_removes_providers_and_types(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider_type("vector_db")
        registry.register_provider(
            make("a", provider_type="vector_db", capabilities=("chat",))
        )
        registry.clear()
        assert registry.list_providers() == ()
        assert not registry.contains_provider("a")
        assert not registry.is_known_type("vector_db")


class TestRegistrationModel:
    def test_registration_is_immutable(self) -> None:
        registration = make("a")
        with pytest.raises(AttributeError):
            registration.provider_name = "renamed"  # type: ignore[misc]

    def test_priority_ordering_semantics(self) -> None:
        registry = ProviderRegistry()
        registry.register_provider(
            make("low", capabilities=("chat",), priority=0)
        )
        registry.register_provider(
            make("high", capabilities=("chat",), priority=100)
        )
        assert registry.resolve_provider("chat").provider.provider_id == "high"
