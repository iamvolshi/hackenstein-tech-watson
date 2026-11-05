"""Tests for the Runtime Bootstrap — the fifth executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.bootstrap import (
    BootstrapGraph,
    BootstrappedPlatform,
    BootstrappedService,
    BootstrapSummary,
    bootstrap,
    bootstrap_service,
    derive_summary,
    verify_graph,
)
from erie.platform.composer import (
    CompositionDependency,
    CompositionPlan,
    CompositionService,
    CompositionSummary,
    compose,
)
from erie.platform.exceptions import (
    BootstrapError,
    BootstrapValidationError,
    IncompleteBootstrapError,
    PlatformError,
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
    capabilities: tuple[str, ...] = (),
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
    capabilities: tuple[str, ...] = ("chat",),
) -> None:
    registry.register_provider(
        ProviderRegistration(
            provider_id=provider_id,
            provider_name=name,
            provider_type=provider_type,
            version="1.0.0",
            capabilities=tuple(ProviderCapability(c) for c in capabilities),
        )
    )


def make_plan(
    adapter_ids: tuple[str, ...],
    dependencies: dict[str, tuple[str, ...]] | None = None,
    capabilities: dict[str, tuple[str, ...]] | None = None,
) -> CompositionPlan:
    adapters = AdapterRegistry()
    for adapter_id in adapter_ids:
        add_adapter(
            adapters,
            adapter_id,
            capabilities=(capabilities or {}).get(adapter_id, ()),
            dependencies=(dependencies or {}).get(adapter_id, ()),
        )
    return compose(adapters, ProviderRegistry())


def make_chain_plan(depth: int) -> CompositionPlan:
    ids = [f"adapter_{i}" for i in range(depth)]
    deps = {ids[i]: (ids[i + 1],) for i in range(depth - 1)}
    return make_plan(tuple(ids), dependencies=deps)


class TestEmptyPlan:
    def test_empty_plan_bootstraps(self) -> None:
        platform = bootstrap(make_plan(()))
        assert platform.bootstrap_graph.services == ()
        assert platform.bootstrap_graph.startup_order == ()
        assert platform.summary.service_count == 0
        assert platform.summary.startup_stage_count == 0

    def test_empty_platform_id_deterministic(self) -> None:
        a = bootstrap(make_plan(()))
        b = bootstrap(make_plan(()))
        assert a.platform_id == b.platform_id
        assert a.platform_id.startswith("platform_")

    def test_empty_verify_graph_valid(self) -> None:
        assert verify_graph(make_plan(())).valid


class TestSingleService:
    def test_single_service(self) -> None:
        plan = make_plan(("adapter_a",))
        platform = bootstrap(plan)
        graph = platform.bootstrap_graph
        assert len(graph.services) == 1
        service = graph.services[0]
        assert isinstance(service, BootstrappedService)
        assert service.adapter_id == "adapter_a"
        assert service.provider_id is None
        assert service.dependency_ids == ()
        assert service.startup_stage == 0
        assert graph.startup_order == (service.service_id,)

    def test_single_service_summary(self) -> None:
        platform = bootstrap(make_plan(("adapter_a",)))
        summary = platform.summary
        assert isinstance(summary, BootstrapSummary)
        assert summary.service_count == 1
        assert summary.startup_stage_count == 1
        assert summary.dependency_count == 0
        assert summary.adapter_count == 1
        assert summary.provider_count == 0


class TestDependencyChains:
    def test_chain_stages(self) -> None:
        plan = make_chain_plan(3)
        platform = bootstrap(plan)
        stages = {s.adapter_id: s.startup_stage for s in platform.bootstrap_graph.services}
        assert stages == {
            "adapter_2": 0,
            "adapter_1": 1,
            "adapter_0": 2,
        }
        assert platform.summary.startup_stage_count == 3

    def test_chain_preserves_startup_order(self) -> None:
        plan = make_chain_plan(4)
        platform = bootstrap(plan)
        assert platform.bootstrap_graph.startup_order == plan.startup_order

    def test_dependency_edges_preserved(self) -> None:
        plan = make_chain_plan(2)
        platform = bootstrap(plan)
        assert len(platform.bootstrap_graph.dependency_edges) == 1
        edge = platform.bootstrap_graph.dependency_edges[0]
        assert isinstance(edge, CompositionDependency)
        assert edge.required


class TestBranching:
    def test_branching_stages(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_app", dependencies=("adapter_left", "adapter_right"))
        add_adapter(adapters, "adapter_left", dependencies=("adapter_base",))
        add_adapter(adapters, "adapter_right", dependencies=("adapter_base",))
        add_adapter(adapters, "adapter_base")
        plan = compose(adapters, ProviderRegistry())
        platform = bootstrap(plan)
        stages = {
            s.adapter_id: s.startup_stage for s in platform.bootstrap_graph.services
        }
        assert stages["adapter_base"] == 0
        assert stages["adapter_left"] == 1
        assert stages["adapter_right"] == 1
        assert stages["adapter_app"] == 2
        assert platform.summary.startup_stage_count == 3

    def test_independent_services_single_stage(self) -> None:
        plan = make_plan(("adapter_a", "adapter_b", "adapter_c"))
        platform = bootstrap(plan)
        assert all(s.startup_stage == 0 for s in platform.bootstrap_graph.services)
        assert platform.summary.startup_stage_count == 1


class TestDeterministicConstruction:
    def test_same_plan_same_result(self) -> None:
        a = bootstrap(make_plan(("adapter_a", "adapter_b")))
        b = bootstrap(make_plan(("adapter_a", "adapter_b")))
        assert a == b

    def test_platform_references_plan(self) -> None:
        plan = make_plan(("adapter_a",))
        platform = bootstrap(plan)
        assert platform.composition_plan is plan

    def test_platform_id_differs_by_service_set(self) -> None:
        a = bootstrap(make_plan(("adapter_a",)))
        b = bootstrap(make_plan(("adapter_a", "adapter_b")))
        assert a.platform_id != b.platform_id


class TestBootstrapService:
    def test_bootstrap_single_service(self) -> None:
        plan = make_plan(("adapter_a",))
        service = bootstrap_service(plan, plan.services[0].service_id)
        assert service.adapter_id == "adapter_a"
        assert service.startup_stage == 0

    def test_bootstrap_service_stage(self) -> None:
        plan = make_chain_plan(3)
        service = bootstrap_service(plan, plan.services[2].service_id)
        assert service.startup_stage == 2

    def test_unknown_service_raises(self) -> None:
        plan = make_plan(("adapter_a",))
        with pytest.raises(BootstrapValidationError, match="not in the plan"):
            bootstrap_service(plan, "service_unknown")

    def test_unknown_service_is_platform_error(self) -> None:
        plan = make_plan(("adapter_a",))
        with pytest.raises(PlatformError):
            bootstrap_service(plan, "service_unknown")

    def test_bootstrap_is_bootstrap_error_base(self) -> None:
        plan = make_plan(("adapter_a",))
        with pytest.raises(BootstrapError):
            bootstrap_service(plan, "service_unknown")


class TestVerifyGraph:
    def test_valid_plan(self) -> None:
        result = verify_graph(make_plan(("adapter_a", "adapter_b")))
        assert result.valid
        assert result.issues == ()

    def test_none_plan(self) -> None:
        result = verify_graph(None)
        assert isinstance(result, ValidationResult)
        assert not result.valid
        assert result.issues[0].code == "missing_plan"

    def test_unresolved_dependency(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_1", "adapter_a", None),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        bad = CompositionPlan(
            services=(
                CompositionService(
                    "service_1", "adapter_a", None, ("service_missing",)
                ),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        result = verify_graph(bad)
        codes = {issue.code for issue in result.issues}
        assert "unresolved_dependency" in codes
        assert verify_graph(plan).valid

    def test_duplicate_service(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_1", "adapter_a", None),
                CompositionService("service_1", "adapter_b", None),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        result = verify_graph(plan)
        codes = {issue.code for issue in result.issues}
        assert "duplicate_service" in codes

    def test_invalid_dependency_edge(self) -> None:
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
        result = verify_graph(plan)
        codes = {issue.code for issue in result.issues}
        assert "invalid_dependency_edge" in codes

    def test_incomplete_startup_order(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService("service_1", "adapter_a", None),
                CompositionService("service_2", "adapter_b", None),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        result = verify_graph(plan)
        codes = {issue.code for issue in result.issues}
        assert "incomplete_startup_order" in codes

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
        result = verify_graph(plan)
        codes = {issue.code for issue in result.issues}
        assert "startup_order_violation" in codes

    def test_summary_inconsistent(self) -> None:
        plan = make_plan(("adapter_a",))
        bad = CompositionPlan(
            services=plan.services,
            dependencies=plan.dependencies,
            startup_order=plan.startup_order,
            summary=CompositionSummary(
                service_count=0,
                provider_count=0,
                adapter_count=0,
                dependency_count=0,
                startup_stages=0,
            ),
        )
        result = verify_graph(bad)
        codes = {issue.code for issue in result.issues}
        assert "summary_inconsistent" in codes


class TestBootstrapRejectsIncomplete:
    def test_bootstrap_invalid_plan_raises(self) -> None:
        plan = CompositionPlan(
            services=(
                CompositionService(
                    "service_1", "adapter_a", None, ("service_missing",)
                ),
            ),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        with pytest.raises(IncompleteBootstrapError, match="incomplete"):
            bootstrap(plan)

    def test_bootstrap_is_bootstrap_error(self) -> None:
        plan = CompositionPlan(
            services=(),
            dependencies=(),
            startup_order=("service_1",),
            summary=None,
        )
        with pytest.raises(BootstrapError):
            bootstrap(plan)


class TestSummary:
    def test_provider_and_adapter_counts(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=("chat",))
        add_adapter(adapters, "adapter_b", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        plan = compose(adapters, providers)
        platform = bootstrap(plan)
        summary = platform.summary
        assert summary.service_count == 2
        assert summary.adapter_count == 2
        assert summary.provider_count == 1
        assert summary.dependency_count == 0

    def test_derive_summary_matches_bootstrap(self) -> None:
        plan = make_chain_plan(3)
        derived = derive_summary(plan)
        assert derived == bootstrap(plan).summary

    def test_provider_reference_preserved(self) -> None:
        adapters = AdapterRegistry()
        add_adapter(adapters, "adapter_a", capabilities=("chat",))
        providers = ProviderRegistry()
        add_provider(providers, "provider_p", capabilities=("chat",))
        platform = bootstrap(compose(adapters, providers))
        assert platform.bootstrap_graph.services[0].provider_id == "provider_p"


class TestModels:
    def test_models_are_immutable(self) -> None:
        platform = bootstrap(make_plan(("adapter_a",)))
        assert isinstance(platform, BootstrappedPlatform)
        assert isinstance(platform.bootstrap_graph, BootstrapGraph)
        with pytest.raises(AttributeError):
            platform.platform_id = "x"  # type: ignore[misc]
        with pytest.raises(AttributeError):
            platform.bootstrap_graph.startup_order = ()  # type: ignore[misc]

    def test_graph_references_only(self) -> None:
        plan = make_plan(("adapter_a",))
        platform = bootstrap(plan)
        service = platform.bootstrap_graph.services[0]
        assert service.adapter_id == "adapter_a"
        assert service.provider_id is None
