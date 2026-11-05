"""Tests for the Dependency Resolver — the second executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import (
    CircularDependencyError,
    InvalidAdapterError,
    MissingDependencyError,
    PlatformError,
    UnknownAdapterError,
)
from erie.platform.registry import AdapterRegistration, AdapterRegistry, AdapterType
from erie.platform.resolver import (
    dependency_graph,
    resolve,
    resolve_one,
    startup_order,
    validate_dependencies,
)


def add(
    registry: AdapterRegistry,
    adapter_id: str,
    adapter_type: AdapterType = AdapterType.STORAGE,
    name: str = "test",
    version: str = "1.0.0",
    dependencies: tuple[str, ...] = (),
    optional_dependencies: tuple[str, ...] = (),
) -> None:
    registry.register(
        AdapterRegistration(
            adapter_id=adapter_id,
            adapter_type=adapter_type,
            adapter_name=name,
            version=version,
            dependencies=dependencies,
            optional_dependencies=optional_dependencies,
        )
    )


def order_ids(registry: AdapterRegistry) -> tuple[str, ...]:
    return tuple(r.adapter_id for r in resolve(registry).adapters)


class TestSingleAdapter:
    def test_resolve_single(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a")
        result = resolve(registry)
        assert len(result.adapters) == 1
        assert result.adapters[0].adapter_id == "adapter_a"
        assert result.adapters[0].dependencies == ()
        assert order_ids(registry) == ("adapter_a",)

    def test_startup_order_single(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a")
        assert startup_order(registry) == ("adapter_a",)

    def test_empty_registry(self) -> None:
        assert resolve(AdapterRegistry()).adapters == ()
        assert startup_order(AdapterRegistry()) == ()

    def test_summary_single(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a")
        summary = resolve(registry).summary
        assert summary is not None
        assert summary.adapter_count == 1
        assert summary.required_dependency_count == 0
        assert summary.resolved_optional_count == 0
        assert summary.unresolved_optional_count == 0
        assert summary.is_acyclic


class TestDependencyChains:
    def test_chain_orders_dependencies_first(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_c",))
        add(registry, "adapter_c")
        assert order_ids(registry) == ("adapter_c", "adapter_b", "adapter_a")

    def test_long_chain(self) -> None:
        registry = AdapterRegistry()
        add(registry, "n5", dependencies=("n4",))
        add(registry, "n4", dependencies=("n3",))
        add(registry, "n3", dependencies=("n2",))
        add(registry, "n2", dependencies=("n1",))
        add(registry, "n1")
        assert order_ids(registry) == ("n1", "n2", "n3", "n4", "n5")


class TestBranching:
    def test_diamond(self) -> None:
        registry = AdapterRegistry()
        add(registry, "app", dependencies=("left", "right"))
        add(registry, "left", dependencies=("base",))
        add(registry, "right", dependencies=("base",))
        add(registry, "base")
        ordered = order_ids(registry)
        assert ordered[0] == "base"
        assert set(ordered[1:3]) == {"left", "right"}
        assert ordered[3] == "app"

    def test_fan_in_fan_out(self) -> None:
        registry = AdapterRegistry()
        add(registry, "top", dependencies=("mid1", "mid2", "mid3"))
        add(registry, "mid1", dependencies=("bottom",))
        add(registry, "mid2", dependencies=("bottom",))
        add(registry, "mid3", dependencies=("bottom",))
        add(registry, "bottom")
        ordered = order_ids(registry)
        assert ordered[0] == "bottom"
        assert set(ordered[1:4]) == {"mid1", "mid2", "mid3"}
        assert ordered[4] == "top"


class TestOptionalDependencies:
    def test_present_optional_orders_after(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", optional_dependencies=("adapter_b",))
        add(registry, "adapter_b")
        result = resolve(registry)
        assert order_ids(registry) == ("adapter_b", "adapter_a")
        resolved = result.adapters[1]
        assert resolved.optional_dependencies == ("adapter_b",)

    def test_absent_optional_excluded(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", optional_dependencies=("missing_opt",))
        result = resolve(registry)
        assert order_ids(registry) == ("adapter_a",)
        assert result.adapters[0].optional_dependencies == ()
        summary = result.summary
        assert summary is not None
        assert summary.resolved_optional_count == 0
        assert summary.unresolved_optional_count == 1

    def test_optional_mixed(self) -> None:
        registry = AdapterRegistry()
        add(
            registry,
            "adapter_a",
            dependencies=("req",),
            optional_dependencies=("opt_present", "opt_absent"),
        )
        add(registry, "req")
        add(registry, "opt_present")
        result = resolve(registry)
        assert order_ids(registry) == ("opt_present", "req", "adapter_a")
        summary = result.summary
        assert summary is not None
        assert summary.required_dependency_count == 1
        assert summary.resolved_optional_count == 1
        assert summary.unresolved_optional_count == 1


class TestMissingDependencies:
    def test_required_missing_raises(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_c",))
        add(registry, "adapter_c", dependencies=("ghost",))
        with pytest.raises(MissingDependencyError, match="ghost"):
            resolve(registry)

    def test_missing_is_platform_error(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost",))
        with pytest.raises(PlatformError):
            resolve(registry)

    def test_startup_order_missing_raises(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost",))
        with pytest.raises(MissingDependencyError, match="ghost"):
            startup_order(registry)

    def test_missing_message_lists_all(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost_1", "ghost_2"))
        with pytest.raises(MissingDependencyError, match="ghost_1.*ghost_2"):
            resolve(registry)


class TestCycleDetection:
    def test_direct_cycle(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_a",))
        with pytest.raises(CircularDependencyError) as exc_info:
            resolve(registry)
        assert "adapter_a" in str(exc_info.value)
        assert "adapter_b" in str(exc_info.value)

    def test_three_cycle(self) -> None:
        registry = AdapterRegistry()
        add(registry, "x", dependencies=("y",))
        add(registry, "y", dependencies=("z",))
        add(registry, "z", dependencies=("x",))
        with pytest.raises(CircularDependencyError) as exc_info:
            resolve(registry)
        for member in ("x", "y", "z"):
            assert member in str(exc_info.value)

    def test_cycle_with_optional_edge(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", optional_dependencies=("adapter_a",))
        with pytest.raises(CircularDependencyError):
            resolve(registry)

    def test_startup_order_cycle_raises(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_a",))
        with pytest.raises(CircularDependencyError):
            startup_order(registry)

    def test_cycle_is_platform_error(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_a",))
        with pytest.raises(PlatformError):
            resolve(registry)


class TestDuplicateDependencies:
    def test_duplicate_within_required(self) -> None:
        registry = AdapterRegistry()
        add(registry, "dep")
        add(registry, "adapter_a", dependencies=("dep", "dep"))
        with pytest.raises(InvalidAdapterError, match="duplicate"):
            resolve(registry)

    def test_duplicate_across_required_and_optional(self) -> None:
        registry = AdapterRegistry()
        add(registry, "dep")
        add(
            registry,
            "adapter_a",
            dependencies=("dep",),
            optional_dependencies=("dep",),
        )
        with pytest.raises(InvalidAdapterError, match="duplicate"):
            resolve(registry)


class TestSelfDependency:
    def test_self_required(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_a",))
        with pytest.raises(InvalidAdapterError, match="itself"):
            resolve(registry)

    def test_self_optional(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", optional_dependencies=("adapter_a",))
        with pytest.raises(InvalidAdapterError, match="itself"):
            resolve(registry)


class TestDeterministicOrdering:
    def test_insertion_order_independent(self) -> None:
        def build(insertions: list[str]) -> tuple[str, ...]:
            registry = AdapterRegistry()
            for adapter_id in insertions:
                add(registry, adapter_id, name="n", version="1.0.0")
            return order_ids(registry)

        forward = build(["a", "b", "c"])
        reverse = build(["c", "b", "a"])
        assert forward == reverse == ("a", "b", "c")

    def test_tie_break_by_type(self) -> None:
        registry = AdapterRegistry()
        add(registry, "z", AdapterType.APPLICATION, "n", "1.0.0")
        add(registry, "a", AdapterType.STORAGE, "n", "1.0.0")
        assert order_ids(registry) == ("z", "a")

    def test_tie_break_by_name_then_version(self) -> None:
        registry = AdapterRegistry()
        add(registry, "one", AdapterType.STORAGE, "beta", "1.0.0")
        add(registry, "two", AdapterType.STORAGE, "alpha", "2.0.0")
        add(registry, "three", AdapterType.STORAGE, "alpha", "1.0.0")
        assert order_ids(registry) == ("three", "two", "one")

    def test_tie_break_by_id(self) -> None:
        registry = AdapterRegistry()
        add(registry, "zz", AdapterType.STORAGE, "n", "1.0.0")
        add(registry, "aa", AdapterType.STORAGE, "n", "1.0.0")
        assert order_ids(registry) == ("aa", "zz")

    def test_ready_equals_emit_in_key_order(self) -> None:
        registry = AdapterRegistry()
        add(registry, "top", dependencies=("m1", "m2", "m3"))
        add(registry, "m3", dependencies=("base",))
        add(registry, "m2", dependencies=("base",))
        add(registry, "m1", dependencies=("base",))
        add(registry, "base")
        ordered = order_ids(registry)
        assert ordered[0] == "base"
        mid = tuple(r for r in ordered if r.startswith("m"))
        assert mid == tuple(sorted(mid))


class TestResolveOne:
    def test_resolve_one_chain_member(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b")
        resolved = resolve_one(registry, "adapter_a")
        assert resolved.adapter_id == "adapter_a"
        assert resolved.dependencies == ("adapter_b",)

    def test_resolve_one_unknown(self) -> None:
        registry = AdapterRegistry()
        with pytest.raises(UnknownAdapterError, match="not registered"):
            resolve_one(registry, "ghost")

    def test_resolve_one_missing_dependency(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost",))
        with pytest.raises(MissingDependencyError, match="ghost"):
            resolve_one(registry, "adapter_a")

    def test_resolve_one_optional_absent(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", optional_dependencies=("ghost",))
        resolved = resolve_one(registry, "adapter_a")
        assert resolved.optional_dependencies == ()


class TestValidation:
    def test_clean_is_valid(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b")
        result = validate_dependencies(registry)
        assert result.valid
        assert result.issues == ()

    def test_reports_missing(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost",))
        result = validate_dependencies(registry)
        assert not result.valid
        codes = {issue.code for issue in result.issues}
        assert "missing_dependency" in codes

    def test_reports_cycle(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_a",))
        result = validate_dependencies(registry)
        assert not result.valid
        codes = {issue.code for issue in result.issues}
        assert "circular_dependency" in codes

    def test_reports_duplicate_and_self(self) -> None:
        registry = AdapterRegistry()
        add(registry, "dep")
        add(registry, "adapter_a", dependencies=("dep", "dep"))
        add(registry, "adapter_self", dependencies=("adapter_self",))
        result = validate_dependencies(registry)
        codes = {issue.code for issue in result.issues}
        assert "duplicate_dependency" in codes
        assert "self_dependency" in codes


class TestDependencyGraph:
    def test_nodes_sorted(self) -> None:
        registry = AdapterRegistry()
        add(registry, "z", AdapterType.RUNTIME, "n", "1.0.0")
        add(registry, "a", AdapterType.STORAGE, "n", "1.0.0")
        graph = dependency_graph(registry)
        assert [node.adapter_id for node in graph.nodes] == ["z", "a"]
        assert not graph.has_cycle

    def test_edges(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b")
        graph = dependency_graph(registry)
        assert ("adapter_a", "adapter_b") in graph.edges
        assert graph.optional_edges == ()

    def test_optional_edges(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", optional_dependencies=("adapter_b",))
        add(registry, "adapter_b")
        graph = dependency_graph(registry)
        assert ("adapter_a", "adapter_b") in graph.optional_edges

    def test_has_cycle(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("adapter_b",))
        add(registry, "adapter_b", dependencies=("adapter_a",))
        assert dependency_graph(registry).has_cycle

    def test_edges_sorted_deterministic(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_b", dependencies=("dep1",))
        add(registry, "adapter_a", dependencies=("dep2", "dep1"))
        add(registry, "dep1")
        add(registry, "dep2")
        graph = dependency_graph(registry)
        assert graph.edges == (
            ("adapter_a", "dep1"),
            ("adapter_a", "dep2"),
            ("adapter_b", "dep1"),
        )

    def test_nodes_declare_all_dependencies(self) -> None:
        registry = AdapterRegistry()
        add(registry, "adapter_a", dependencies=("ghost",))
        graph = dependency_graph(registry)
        assert graph.nodes[0].dependencies == ("ghost",)
