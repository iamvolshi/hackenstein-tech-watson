"""Tests for the Service Composer — the fourth executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.composer import (
    CompositionDependency,
    CompositionPlan,
    CompositionService,
    CompositionSummary,
    _service_id,
    compose,
    compose_service,
    startup_plan,
    validate_plan,
)
from erie.platform.exceptions import (
    CircularDependencyError,
    CompositionError,
    MissingDependencyError,
    UnknownAdapterError,
    UnresolvedCompositionError,
)
from erie.platform.providers import (
    ProviderCapability,
    ProviderRegistration,
    ProviderRegistry,
)
from erie.platform.registry import AdapterRegistration, AdapterRegistry, AdapterType
from erie.platform.validation import ValidationResult


def add_adapter(
    registry: AdapterRegistry,
    adapter_id: str,
    adapter_type: AdapterType = AdapterType.STORAGE,
    name: str = "test",
    version: str = "1.0.0",
    capabilities: tuple[str, ...] = ("chat",),
    dependencies: tuple[str, ...] = (),
    optional_dependencies: tuple[str, ...] = (),
) -> None:
    registry.register(
        AdapterRegistration(
            adapter_id=adapter_id,
            adapter_type=adapter_type,
            adapter_name=name,
            version=version,
            capabilities=capabilities,
            dependencies=dependencies,
            optional_dependencies=optional_dependencies,
        )
    )


def add_provider(
    registry: ProviderRegistry,
    provider_id: str,
    name: str = "test",
    provider_type: str = "llm",
    version: str = "1.0.0",
    capabilities: tuple[str, ...] = ("chat",),
    priority: int = 0,
) -> None:
    registry.register_provider(
        ProviderRegistration(
            provider_id=provider_id,
            provider_name=name,
            provider_type=provider_type,
            version=version,
            capabilities=tuple(ProviderCapability(c) for c in capabilities),
            priority=priority,
        )
    )


class TestComposeSingle:
    def test_single_provider_service(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_chat")
        providers = ProviderRegistry()
        add_provider(providers, "provider_openai", name="openai")
        plan = compose(adapters, providers)
        assert len(plan.services) == 1
        service = plan.services[0]
        assert service.adapter_id == "adapter_chat"
        assert service.provider_id == "provider_openai"
        assert service.dependency_ids == ()
        assert service.startup_order == 0
        assert plan.startup_order == (service.service_id,)

    def test_single_providerless_service(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_storage", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        assert plan.services[0].provider_id is None

    def test_empty_plan(self) -> None:
        plan = compose(AdapterRegistry(), ProviderRegistry())
        assert plan.services == ()
        assert plan.dependencies == ()
        assert plan.startup_order == ()
        assert plan.summary is not None
        assert plan.summary.service_count == 0
        assert plan.summary.startup_stages == 0

    def test_service_id_is_deterministic(self) -> None:
        a = _service_id("adapter_chat")
        b = _service_id("adapter_chat")
        assert a == b
        assert a.startswith("service_")
        assert a != _service_id("adapter_other")


class TestMultipleServices:
    def test_multiple_services(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=("chat",))
        add_adapter(adapters, "adapter_b", capabilities=())
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        plan = compose(adapters, providers)
        assert plan.summary is not None
        assert plan.summary.service_count == 2
        assert len(plan.services) == 2

    def test_dependency_chain_order(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_app", dependencies=("adapter_db",))
        add_adapter(adapters, "adapter_db", dependencies=("adapter_base",))
        add_adapter(adapters, "adapter_base", capabilities=())
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        plan = compose(adapters, providers)
        order = plan.startup_order
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert order == (
            by_adapter["adapter_base"],
            by_adapter["adapter_db"],
            by_adapter["adapter_app"],
        )

    def test_dependencies_are_service_ids(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(
            adapters, "adapter_app", dependencies=("adapter_db",), capabilities=()
        )
        add_adapter(adapters, "adapter_db", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        app = next(s for s in plan.services if s.adapter_id == "adapter_app")
        assert app.dependency_ids == (_service_id("adapter_db"),)

    def test_optional_dependency_included(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(
            adapters,
            "adapter_app",
            optional_dependencies=("adapter_opt",),
            capabilities=(),
        )
        add_adapter(adapters, "adapter_opt", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        app = next(s for s in plan.services if s.adapter_id == "adapter_app")
        assert _service_id("adapter_opt") in app.dependency_ids
        dep = next(d for d in plan.dependencies if d.source_service == app.service_id)
        assert not dep.required


class TestProviderSelection:
    def test_provider_resolved_for_adapter(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_chat", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_low", name="low", priority=1)
        add_provider(providers, "provider_high", name="high", priority=10)
        plan = compose(adapters, providers)
        assert plan.services[0].provider_id == "provider_high"

    def test_unresolved_provider_raises(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_chat", capabilities=("chat",))
        with pytest.raises(UnresolvedCompositionError, match="chat"):
            compose(adapters, ProviderRegistry())

    def test_unresolved_is_composition_error(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_chat", capabilities=("chat",))
        with pytest.raises(CompositionError):
            compose(adapters, ProviderRegistry())

    def test_multi_capability_uses_primary(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(
            adapters,
            "adapter_x",
            capabilities=("chat", "reasoning"),
        )
        providers = ProviderRegistry()
        add_provider(providers, "provider_chat", capabilities=("chat",))
        add_provider(providers, "provider_reason", capabilities=("reasoning",))
        plan = compose(adapters, providers)
        assert plan.services[0].provider_id == "provider_chat"


class TestDeterministicOrdering:
    def test_insertion_order_independent(self) -> None:
        def build(order: list[str]) -> tuple[str, ...]:
            adapters = AdapterRegistry()
            for adapter_id in order:
                add_adapter(adapters, adapter_id, capabilities=())
            return compose(adapters, ProviderRegistry()).startup_order

        assert build(["a", "b", "c"]) == build(["c", "b", "a"])

    def test_tie_break_by_adapter_type(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "z", AdapterType.APPLICATION, capabilities=())
        add_adapter(adapters, "a", AdapterType.STORAGE, capabilities=())
        plan = compose(adapters, ProviderRegistry())
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert plan.startup_order == (
            by_adapter["z"],
            by_adapter["a"],
        )

    def test_tie_break_by_adapter_name(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "one", name="beta", capabilities=())
        add_adapter(adapters, "two", name="alpha", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert plan.startup_order == (by_adapter["two"], by_adapter["one"])

    def test_tie_break_by_provider_priority(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_low", capabilities=("chat",))
        add_adapter(adapters, "adapter_high", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_lo", name="same", priority=1)
        add_provider(providers, "provider_hi", name="same", priority=50)
        plan = compose(adapters, providers)
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert plan.startup_order == (
            by_adapter["adapter_high"],
            by_adapter["adapter_low"],
        )

    def test_tie_break_by_provider_id(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_zz", capabilities=("chat",))
        add_adapter(adapters, "adapter_aa", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_zz", name="same", priority=5)
        add_provider(providers, "provider_aa", name="same", priority=5)
        plan = compose(adapters, providers)
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert plan.startup_order == (
            by_adapter["adapter_aa"],
            by_adapter["adapter_zz"],
        )

    def test_dependency_constraint_overrides_key(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(
            adapters,
            "adapter_app",
            dependencies=("adapter_base",),
            capabilities=(),
        )
        add_adapter(adapters, "adapter_base", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        by_adapter = {s.adapter_id: s.service_id for s in plan.services}
        assert plan.startup_order == (
            by_adapter["adapter_base"],
            by_adapter["adapter_app"],
        )


class TestComposeService:
    def test_single_service_composition(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_chat", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        service = compose_service(adapters, providers, "adapter_chat")
        assert isinstance(service, CompositionService)
        assert service.adapter_id == "adapter_chat"
        assert service.provider_id == "provider_p"
        assert service.startup_order == 0

    def test_unknown_adapter(self) -> None:
        with pytest.raises(UnknownAdapterError):
            compose_service(AdapterRegistry(), ProviderRegistry(), "ghost")

    def test_missing_dependency_raises(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_app", dependencies=("ghost",), capabilities=())
        with pytest.raises(UnresolvedCompositionError, match="ghost"):
            compose_service(adapters, ProviderRegistry(), "adapter_app")

    def test_service_metadata_copied(self) -> None:
        adapters = AdapterRegistry()
        adapters.register(
            AdapterRegistration(
                adapter_id="adapter_x",
                adapter_type=AdapterType.STORAGE,
                adapter_name="x",
                version="1.0.0",
                capabilities=(),
                metadata={"region": "us"},
            )
        )
        service = compose_service(adapters, ProviderRegistry(), "adapter_x")
        assert service.metadata == {"region": "us"}


class TestStartupPlan:
    def test_returns_service_ids(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=())
        add_adapter(adapters, "adapter_b", capabilities=())
        order = startup_plan(adapters, ProviderRegistry())
        by_adapter = {
            _service_id("adapter_a"),
            _service_id("adapter_b"),
        }
        assert set(order) == by_adapter
        assert len(order) == 2

    def test_propagates_resolver_errors(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", dependencies=("ghost",), capabilities=())
        with pytest.raises(MissingDependencyError):
            compose(adapters, ProviderRegistry())

    def test_propagates_cycle_error(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", dependencies=("adapter_b",), capabilities=())
        add_adapter(adapters, "adapter_b", dependencies=("adapter_a",), capabilities=())
        with pytest.raises(CircularDependencyError):
            compose(adapters, ProviderRegistry())


class TestSummary:
    def test_summary_counts(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_app", dependencies=("adapter_db",))
        add_adapter(adapters, "adapter_db", capabilities=())
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        plan = compose(adapters, providers)
        summary = plan.summary
        assert isinstance(summary, CompositionSummary)
        assert summary.service_count == 2
        assert summary.adapter_count == 2
        assert summary.provider_count == 1
        assert summary.dependency_count == 1
        assert summary.startup_stages == 2

    def test_startup_stages_independent(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=())
        add_adapter(adapters, "adapter_b", capabilities=())
        add_adapter(adapters, "adapter_c", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        assert plan.summary is not None
        assert plan.summary.startup_stages == 1


class TestValidatePlan:
    def test_valid_plan(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(
            adapters, "adapter_app", dependencies=("adapter_db",), capabilities=()
        )
        add_adapter(adapters, "adapter_db", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        result = validate_plan(plan)
        assert result.valid
        assert result.issues == ()

    def test_none_plan(self) -> None:
        result = validate_plan(None)
        assert isinstance(result, ValidationResult)
        assert not result.valid

    def test_invalid_dependency_reference(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService(
                    service_id="service_1",
                    adapter_id="adapter_a",
                    provider_id=None,
                    dependency_ids=("service_missing",),
                ),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        result = validate_plan(plan)
        codes = {issue.code for issue in result.issues}
        assert "invalid_dependency_reference" in codes

    def test_duplicate_service_id(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_1", "adapter_a", None),
                CompositionService("service_1", "adapter_b", None),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        result = validate_plan(plan)
        codes = {issue.code for issue in result.issues}
        assert "duplicate_service_id" in codes
        assert "invalid_startup_order" in codes

    def test_startup_order_violation(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_app", "adapter_app", None),
                CompositionService("service_db", "adapter_db", None),
            ),
            dependencies=(
                CompositionDependency("service_app", "service_db", True),
            ),
            startup_order=("service_app", "service_db"),
            summary=None,
        )
        result = validate_plan(plan)
        codes = {issue.code for issue in result.issues}
        assert "startup_order_violation" in codes

    def test_inconsistent_summary(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=())
        plan = compose(adapters, ProviderRegistry())
        plan = CompositionPlan(
            services=plan.services,
            dependencies=plan.dependencies,
            startup_order=plan.startup_order,
            summary=CompositionSummary(0, 0, 0, 0, 0),
        )
        result = validate_plan(plan)
        codes = {issue.code for issue in result.issues}
        assert "summary_inconsistent" in codes

    def test_invalid_dependency_target(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_1", "adapter_a", None),
            ),
            dependencies=(
                CompositionDependency("service_1", "service_missing", True),
            ),
            startup_order=("service_1",),
            summary=None,
        )
        result = validate_plan(plan)
        codes = {issue.code for issue in result.issues}
        assert "invalid_dependency_target" in codes


class TestPlanIsMetadata:
    def test_models_are_immutable(self) -> None:
        plan = compose(AdapterRegistry(), ProviderRegistry())
        assert isinstance(plan, CompositionPlan)
        with pytest.raises(AttributeError):
            plan.startup_order = ()  # type: ignore[misc]
        with pytest.raises(AttributeError):
            CompositionService("s", "a", None).provider_id = "x"  # type: ignore[misc]
