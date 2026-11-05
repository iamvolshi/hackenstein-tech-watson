"""ERIE Dependency Resolver.

The Dependency Resolver is the second executable Platform service. It consumes
immutable adapter registrations from the Adapter Registry and produces
immutable resolution results: deterministic dependency graphs and
deterministic startup ordering.

The resolver computes. It never instantiates adapters, never performs
dependency injection, and never executes anything.

Dependency model:

  - Required dependencies must be registered; a missing required dependency
    raises :class:`MissingDependencyError`.
  - Optional dependencies may be absent; absent optional dependencies are
    excluded from the graph and ordering.
  - Duplicate dependency ids and self-dependencies are prohibited and raise
    :class:`InvalidAdapterError`.
  - Dependency cycles raise :class:`CircularDependencyError`.

Ordering model:

  - Startup order is a deterministic topological sort computed with Kahn's
    algorithm (``O(V + E)``).
  - When several adapters are ready at the same time, the one with the
    smallest ``(adapter_type, adapter_name, version, adapter_id)`` key is
    emitted first, so ordering never depends on insertion order.
  - Present optional dependencies participate in ordering: if an optional
    dependency exists, the dependent composes after it.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Iterable

from erie.platform.exceptions import (
    CircularDependencyError,
    InvalidAdapterError,
    MissingDependencyError,
)
from erie.platform.registry import AdapterRegistration, AdapterRegistry, AdapterType
from erie.platform.validation import ValidationIssue, ValidationResult

__all__ = [
    "DependencyGraph",
    "DependencyNode",
    "ResolutionResult",
    "ResolutionSummary",
    "ResolvedAdapter",
    "dependency_graph",
    "resolve",
    "resolve_one",
    "startup_order",
    "validate_dependencies",
]


@dataclass(frozen=True)
class ResolvedAdapter:
    """One adapter resolved against a registry.

    ``dependencies`` holds the required dependency ids that exist in the
    registry; ``optional_dependencies`` holds the optional dependency ids that
    exist in the registry. Both are sorted deterministically.
    """

    adapter_id: str
    adapter_type: AdapterType
    adapter_name: str
    version: str
    dependencies: tuple[str, ...] = ()
    optional_dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResolutionSummary:
    """Deterministic counts describing a resolution."""

    adapter_count: int
    required_dependency_count: int
    resolved_optional_count: int
    unresolved_optional_count: int
    is_acyclic: bool


@dataclass(frozen=True)
class ResolutionResult:
    """The outcome of resolving every registered adapter.

    ``adapters`` is ordered as a deterministic startup order.
    """

    adapters: tuple[ResolvedAdapter, ...] = field(default_factory=tuple)
    summary: ResolutionSummary | None = None


@dataclass(frozen=True)
class DependencyNode:
    """A node in the dependency graph: one adapter's declared dependencies."""

    adapter_id: str
    adapter_type: AdapterType
    adapter_name: str
    version: str
    dependencies: tuple[str, ...] = ()
    optional_dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class DependencyGraph:
    """An immutable, deterministic view of registered adapter dependencies.

    ``nodes`` is sorted by ``(adapter_type, adapter_name, version,
    adapter_id)``. ``edges`` and ``optional_edges`` are ``(adapter_id,
    dependency_id)`` pairs that exist in the registry, sorted lexicographically.
    ``has_cycle`` reports whether the graph contains a cycle.
    """

    nodes: tuple[DependencyNode, ...] = field(default_factory=tuple)
    edges: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    optional_edges: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    has_cycle: bool = False


def _order_key(adapter: AdapterRegistration) -> tuple[str, str, str, str]:
    """Deterministic tie-break key independent of insertion order."""
    return (
        adapter.adapter_type.value,
        adapter.adapter_name.lower(),
        adapter.version,
        adapter.adapter_id,
    )


def _validate_single(adapter: AdapterRegistration) -> None:
    """Reject self-dependencies and duplicate dependencies for one adapter."""
    if adapter.adapter_id in adapter.dependencies or (
        adapter.adapter_id in adapter.optional_dependencies
    ):
        raise InvalidAdapterError(
            f"adapter {adapter.adapter_id!r} must not depend on itself."
        )
    seen: set[str] = set()
    for dep in (*adapter.dependencies, *adapter.optional_dependencies):
        if dep in seen:
            raise InvalidAdapterError(
                f"adapter {adapter.adapter_id!r} declares duplicate "
                f"dependency {dep!r}."
            )
        seen.add(dep)


def _resolution_data(
    registry: AdapterRegistry,
) -> tuple[
    dict[str, AdapterRegistration], dict[str, tuple[str, ...]], dict[str, tuple[str, ...]]
]:
    """Build the internal adjacency for a registry, validating declarations."""
    adapters = {adapter.adapter_id: adapter for adapter in registry.list()}
    required: dict[str, tuple[str, ...]] = {}
    optional: dict[str, tuple[str, ...]] = {}
    for adapter_id, adapter in adapters.items():
        _validate_single(adapter)
        required[adapter_id] = tuple(adapter.dependencies)
        optional[adapter_id] = tuple(adapter.optional_dependencies)
    return adapters, required, optional


def _missing_required(
    required: dict[str, tuple[str, ...]], adapters: dict[str, AdapterRegistration]
) -> tuple[str, ...]:
    """Return the sorted unique required dependency ids that are absent."""
    missing: set[str] = set()
    for deps in required.values():
        for dep in deps:
            if dep not in adapters:
                missing.add(dep)
    return tuple(sorted(missing))


def _kahn(
    adapters: dict[str, AdapterRegistration],
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
) -> tuple[list[str], dict[str, AdapterRegistration]]:
    """Deterministic topological sort.

    Returns ``(order, remaining)``; ``remaining`` is non-empty when the graph
    contains a cycle. Present optional dependencies participate in ordering.
    """
    indegree: dict[str, int] = {adapter_id: 0 for adapter_id in adapters}
    dependents: dict[str, list[str]] = {adapter_id: [] for adapter_id in adapters}
    for adapter_id in adapters:
        for dep in (*required[adapter_id], *optional[adapter_id]):
            if dep in adapters:
                indegree[adapter_id] += 1
                dependents[dep].append(adapter_id)

    remaining = dict(adapters)
    ready: list[tuple[tuple[str, str, str, str], str]] = []
    for adapter_id in adapters:
        if indegree[adapter_id] == 0:
            heapq.heappush(ready, (_order_key(adapters[adapter_id]), adapter_id))

    order: list[str] = []
    while ready:
        _, adapter_id = heapq.heappop(ready)
        order.append(adapter_id)
        del remaining[adapter_id]
        for dependent in dependents[adapter_id]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(ready, (_order_key(adapters[dependent]), dependent))
    return order, remaining


def _deps_in(
    adapter_id: str,
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
    within: dict[str, AdapterRegistration],
) -> list[str]:
    return [
        dep
        for dep in (*required[adapter_id], *optional[adapter_id])
        if dep in within
    ]


def _extract_cycle(
    adapters: dict[str, AdapterRegistration],
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
    remaining: dict[str, AdapterRegistration],
) -> tuple[str, ...]:
    """Extract one deterministic cycle from the unprocessable nodes."""
    visiting: set[str] = set()
    visited: set[str] = set()
    path: list[str] = []

    def dfs(adapter_id: str) -> tuple[str, ...] | None:
        if adapter_id in visiting:
            index = path.index(adapter_id)
            return tuple(sorted(set(path[index:] + [adapter_id])))
        if adapter_id in visited:
            return None
        visiting.add(adapter_id)
        path.append(adapter_id)
        for dep in _deps_in(adapter_id, required, optional, remaining):
            found = dfs(dep)
            if found is not None:
                return found
        path.pop()
        visiting.discard(adapter_id)
        visited.add(adapter_id)
        return None

    for adapter_id in sorted(remaining, key=lambda aid: _order_key(adapters[aid])):
        found = dfs(adapter_id)
        if found is not None:
            return found
    return tuple(sorted(remaining))


def _topo_order(
    adapters: dict[str, AdapterRegistration],
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
) -> list[str]:
    """Topological order, raising :class:`CircularDependencyError` on cycles."""
    order, remaining = _kahn(adapters, required, optional)
    if remaining:
        cycle = _extract_cycle(adapters, required, optional, remaining)
        raise CircularDependencyError(
            "circular dependency detected among: " + ", ".join(cycle) + "."
        )
    return order


def _sorted_existing(
    dep_ids: Iterable[str],
    adapters: dict[str, AdapterRegistration],
) -> tuple[str, ...]:
    return tuple(
        sorted(
            (dep for dep in dep_ids if dep in adapters),
            key=lambda dep: _order_key(adapters[dep]),
        )
    )


def _build_resolved(
    adapter_id: str,
    adapters: dict[str, AdapterRegistration],
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
) -> ResolvedAdapter:
    adapter = adapters[adapter_id]
    return ResolvedAdapter(
        adapter_id=adapter_id,
        adapter_type=adapter.adapter_type,
        adapter_name=adapter.adapter_name,
        version=adapter.version,
        dependencies=_sorted_existing(required[adapter_id], adapters),
        optional_dependencies=_sorted_existing(optional[adapter_id], adapters),
    )


def _build_summary(
    adapters: dict[str, AdapterRegistration],
    required: dict[str, tuple[str, ...]],
    optional: dict[str, tuple[str, ...]],
) -> ResolutionSummary:
    required_count = sum(len(deps) for deps in required.values())
    resolved_optional = sum(
        1 for deps in optional.values() for dep in deps if dep in adapters
    )
    unresolved_optional = sum(
        1 for deps in optional.values() for dep in deps if dep not in adapters
    )
    return ResolutionSummary(
        adapter_count=len(adapters),
        required_dependency_count=required_count,
        resolved_optional_count=resolved_optional,
        unresolved_optional_count=unresolved_optional,
        is_acyclic=True,
    )


def resolve(registry: AdapterRegistry) -> ResolutionResult:
    """Resolve every registered adapter into a deterministic startup order.

    Raises :class:`MissingDependencyError` for unresolved required
    dependencies and :class:`CircularDependencyError` for cycles.
    """
    adapters, required, optional = _resolution_data(registry)
    missing = _missing_required(required, adapters)
    if missing:
        raise MissingDependencyError(
            "missing required dependencies: " + ", ".join(missing) + "."
        )
    order = _topo_order(adapters, required, optional)
    resolved = tuple(
        _build_resolved(adapter_id, adapters, required, optional)
        for adapter_id in order
    )
    return ResolutionResult(
        adapters=resolved, summary=_build_summary(adapters, required, optional)
    )


def resolve_one(
    registry: AdapterRegistry, adapter_id: str
) -> ResolvedAdapter:
    """Resolve a single registered adapter against the registry.

    Raises :class:`UnknownAdapterError` when the adapter is not registered and
    :class:`MissingDependencyError` when a required dependency is missing.
    """
    adapter = registry.get(adapter_id)
    _validate_single(adapter)
    required = tuple(adapter.dependencies)
    optional = tuple(adapter.optional_dependencies)
    missing = tuple(
        sorted(dep for dep in required if not registry.contains(dep))
    )
    if missing:
        raise MissingDependencyError(
            f"adapter {adapter_id!r} requires missing dependencies: "
            + ", ".join(missing)
            + "."
        )
    present = {a.adapter_id: a for a in registry.list()}
    return ResolvedAdapter(
        adapter_id=adapter.adapter_id,
        adapter_type=adapter.adapter_type,
        adapter_name=adapter.adapter_name,
        version=adapter.version,
        dependencies=_sorted_existing(required, present),
        optional_dependencies=_sorted_existing(optional, present),
    )


def validate_dependencies(registry: AdapterRegistry) -> ValidationResult:
    """Validate all dependency declarations without raising.

    Collects issues for duplicate dependencies, self-dependencies, missing
    required dependencies, and cycles.
    """
    issues: list[ValidationIssue] = []
    adapters = {a.adapter_id: a for a in registry.list()}
    required: dict[str, tuple[str, ...]] = {}
    optional: dict[str, tuple[str, ...]] = {}
    for adapter_id, adapter in adapters.items():
        if adapter.adapter_id in adapter.dependencies or (
            adapter.adapter_id in adapter.optional_dependencies
        ):
            issues.append(
                ValidationIssue(
                    "self_dependency",
                    f"adapter {adapter_id!r} must not depend on itself.",
                )
            )
        seen: set[str] = set()
        for dep in (*adapter.dependencies, *adapter.optional_dependencies):
            if dep in seen:
                issues.append(
                    ValidationIssue(
                        "duplicate_dependency",
                        f"adapter {adapter_id!r} declares duplicate "
                        f"dependency {dep!r}.",
                    )
                )
            seen.add(dep)
        required[adapter_id] = tuple(adapter.dependencies)
        optional[adapter_id] = tuple(adapter.optional_dependencies)

    for adapter_id, deps in required.items():
        for dep in deps:
            if dep not in adapters:
                issues.append(
                    ValidationIssue(
                        "missing_dependency",
                        f"adapter {adapter_id!r} requires missing "
                        f"dependency {dep!r}.",
                    )
                )

    _, remaining = _kahn(adapters, required, optional)
    if remaining:
        cycle = _extract_cycle(adapters, required, optional, remaining)
        issues.append(
            ValidationIssue(
                "circular_dependency",
                "dependency cycle detected among: " + ", ".join(cycle) + ".",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def dependency_graph(registry: AdapterRegistry) -> DependencyGraph:
    """Build an immutable, deterministic dependency graph for a registry.

    ``has_cycle`` reports cycles without raising; structural invalidity such
    as duplicate or self dependencies still raises :class:`InvalidAdapterError`.
    """
    adapters, required, optional = _resolution_data(registry)
    nodes = tuple(
        DependencyNode(
            adapter_id=adapter_id,
            adapter_type=adapter.adapter_type,
            adapter_name=adapter.adapter_name,
            version=adapter.version,
            dependencies=required[adapter_id],
            optional_dependencies=optional[adapter_id],
        )
        for adapter_id, adapter in sorted(
            adapters.items(), key=lambda item: _order_key(item[1])
        )
    )
    edges = tuple(
        sorted(
            (adapter_id, dep)
            for adapter_id in adapters
            for dep in required[adapter_id]
            if dep in adapters
        )
    )
    optional_edges = tuple(
        sorted(
            (adapter_id, dep)
            for adapter_id in adapters
            for dep in optional[adapter_id]
            if dep in adapters
        )
    )
    _, remaining = _kahn(adapters, required, optional)
    return DependencyGraph(
        nodes=nodes,
        edges=edges,
        optional_edges=optional_edges,
        has_cycle=bool(remaining),
    )


def startup_order(registry: AdapterRegistry) -> tuple[str, ...]:
    """Return the deterministic startup order of adapter ids."""
    adapters, required, optional = _resolution_data(registry)
    missing = _missing_required(required, adapters)
    if missing:
        raise MissingDependencyError(
            "missing required dependencies: " + ", ".join(missing) + "."
        )
    return tuple(_topo_order(adapters, required, optional))
