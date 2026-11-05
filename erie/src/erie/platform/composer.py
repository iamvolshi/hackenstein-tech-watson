"""ERIE Service Composer.

The Service Composer is the fourth executable Platform service. It consumes the
Adapter Registry, the Dependency Resolver, and the Provider Registry, and
produces a deterministic :class:`CompositionPlan`.

The composer answers one question: given the registered adapters and providers,
what executable service composition is valid? The plan is the complete
deterministic description of what the Platform would assemble — it is never the
assembled system.

The composer plans. It never instantiates adapters or providers, never performs
dependency injection, and never executes services.

Composition model:

  - Each adapter resolves to at most one :class:`CompositionService` carrying a
    ``service_id``, its ``adapter_id``, an optional ``provider_id``, its
    ``dependency_ids``, and its ``startup_order`` position.
  - Adapter dependencies become :class:`CompositionDependency` edges between
    services; required and present-optional edges both participate in ordering.
  - Provider selection uses :class:`ProviderRegistry.resolve_provider` against
    an adapter's primary capability; adapters without capabilities resolve no
    provider.

Ordering model:

  - Startup order is a deterministic topological sort over services. The
    tie-break key is ``(adapter_type, adapter_name, -provider_priority,
    provider_id)`` so ordering never depends on insertion order and respects
    provider selection semantics (highest priority first).
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Iterable

from erie.platform.exceptions import (
    ProviderResolutionError,
    UnresolvedCompositionError,
)
from erie.platform.identity import SCHEMA_VERSION, SEPARATOR
from erie.platform.providers import ProviderRegistration, ProviderRegistry
from erie.platform.registry import AdapterRegistration, AdapterRegistry
from erie.platform.resolver import startup_order
from erie.platform.validation import ValidationIssue, ValidationResult
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "CompositionDependency",
    "CompositionPlan",
    "CompositionService",
    "CompositionSummary",
    "compose",
    "compose_service",
    "startup_plan",
    "validate_plan",
]

SERVICE_PREFIX = "service_"
SERVICE_HASH_LENGTH = 16


@dataclass(frozen=True)
class CompositionService:
    """One service in a composition plan: references only, no objects."""

    service_id: str
    adapter_id: str
    provider_id: str | None
    dependency_ids: tuple[str, ...] = ()
    startup_order: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CompositionDependency:
    """One resolved dependency edge between two composition services."""

    source_service: str
    target_service: str
    required: bool


@dataclass(frozen=True)
class CompositionSummary:
    """Derived, deterministic counts for a composition plan."""

    service_count: int
    provider_count: int
    adapter_count: int
    dependency_count: int
    startup_stages: int


@dataclass(frozen=True)
class CompositionPlan:
    """One deterministic service composition: metadata only."""

    services: tuple[CompositionService, ...] = field(default_factory=tuple)
    dependencies: tuple[CompositionDependency, ...] = field(default_factory=tuple)
    startup_order: tuple[str, ...] = field(default_factory=tuple)
    summary: CompositionSummary | None = None


def _service_id(adapter_id: str) -> str:
    """Deterministic service id derived from an adapter id + schema version."""
    payload = f"{adapter_id}{SEPARATOR}{SCHEMA_VERSION}"
    return f"{SERVICE_PREFIX}{_truncate(_sha256_hex(payload), SERVICE_HASH_LENGTH)}"


def _service_ids(adapter_ids: Iterable[str]) -> dict[str, str]:
    return {adapter_id: _service_id(adapter_id) for adapter_id in adapter_ids}


def _resolve_provider(
    provider_registry: ProviderRegistry, adapter: AdapterRegistration
) -> ProviderRegistration | None:
    """Resolve at most one provider for an adapter's primary capability."""
    if not adapter.capabilities:
        return None
    try:
        return provider_registry.resolve_provider(adapter.capabilities[0]).provider
    except ProviderResolutionError:
        raise UnresolvedCompositionError(
            f"adapter {adapter.adapter_id!r} advertises capability "
            f"{adapter.capabilities[0]!r} but no provider satisfies it."
        ) from None


def _dependencies_for(
    adapter_registry: AdapterRegistry, adapter: AdapterRegistration
) -> tuple[str, ...]:
    """Resolve the adapter's dependency ids (present required + optional)."""
    present = {a.adapter_id for a in adapter_registry.list()}
    return tuple(
        sorted(
            (
                dep
                for dep in (*adapter.dependencies, *adapter.optional_dependencies)
                if dep in present
            ),
            key=lambda dep: dep,
        )
    )


def _plan_key(
    adapter: AdapterRegistration, provider: ProviderRegistration | None
) -> tuple[str, str, int, str]:
    """Deterministic plan tie-break key for startup ordering."""
    return (
        adapter.adapter_type.value,
        adapter.adapter_name.lower(),
        -provider.priority if provider is not None else 0,
        provider.provider_id if provider is not None else "",
    )


def _plan_stages(
    services: Iterable[CompositionService], service_ids: set[str]
) -> int:
    """Number of startup stages = depth of the service dependency DAG."""
    generation: dict[str, int] = {}
    for service in services:
        gen = 1
        for dependency_id in service.dependency_ids:
            if dependency_id in service_ids:
                gen = max(gen, generation.get(dependency_id, 0) + 1)
        generation[service.service_id] = gen
    if not generation:
        return 0
    return max(generation.values())


def _build_summary(
    services: tuple[CompositionService, ...],
    dependencies: tuple[CompositionDependency, ...],
) -> CompositionSummary:
    providers = {s.provider_id for s in services if s.provider_id is not None}
    service_ids = {s.service_id for s in services}
    return CompositionSummary(
        service_count=len(services),
        provider_count=len(providers),
        adapter_count=len(services),
        dependency_count=len(dependencies),
        startup_stages=_plan_stages(services, service_ids),
    )


def _plan_topo_order(
    adapters: dict[str, AdapterRegistration],
    provider_by_adapter: dict[str, ProviderRegistration | None],
) -> list[str]:
    """Deterministic topological order of adapter ids by the plan key."""
    import heapq

    indegree: dict[str, int] = {adapter_id: 0 for adapter_id in adapters}
    dependents: dict[str, list[str]] = {adapter_id: [] for adapter_id in adapters}
    for adapter_id, adapter in adapters.items():
        for dep in (*adapter.dependencies, *adapter.optional_dependencies):
            if dep in adapters:
                indegree[adapter_id] += 1
                dependents[dep].append(adapter_id)

    ready: list[tuple[tuple[str, str, int, str], str]] = []
    for adapter_id in adapters:
        if indegree[adapter_id] == 0:
            heapq.heappush(
                ready,
                (
                    _plan_key(adapters[adapter_id], provider_by_adapter[adapter_id]),
                    adapter_id,
                ),
            )

    order: list[str] = []
    while ready:
        _, adapter_id = heapq.heappop(ready)
        order.append(adapter_id)
        for dependent in dependents[adapter_id]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(
                    ready,
                    (
                        _plan_key(adapters[dependent], provider_by_adapter[dependent]),
                        dependent,
                    ),
                )
    return order


def compose(
    adapter_registry: AdapterRegistry, provider_registry: ProviderRegistry
) -> CompositionPlan:
    """Compose every registered adapter into a deterministic plan.

    Adapter ordering is validated by :func:`erie.platform.resolver.startup_order`
    (raising for missing dependencies and cycles); provider selection uses
    :func:`ProviderRegistry.resolve_provider`.
    """
    adapter_ids = startup_order(adapter_registry)
    adapters = {a.adapter_id: a for a in adapter_registry.list()}
    service_id_by_adapter = _service_ids(adapter_ids)

    provider_by_adapter: dict[str, ProviderRegistration | None] = {}
    for adapter_id in adapter_ids:
        provider_by_adapter[adapter_id] = _resolve_provider(
            provider_registry, adapters[adapter_id]
        )

    ordered_adapter_ids = _plan_topo_order(adapters, provider_by_adapter)
    position = {adapter_id: index for index, adapter_id in enumerate(ordered_adapter_ids)}

    services: list[CompositionService] = []
    dependencies: list[CompositionDependency] = []
    for adapter_id in ordered_adapter_ids:
        adapter = adapters[adapter_id]
        provider = provider_by_adapter[adapter_id]
        dependency_ids = tuple(
            service_id_by_adapter[dep]
            for dep in _dependencies_for(adapter_registry, adapter)
        )
        services.append(
            CompositionService(
                service_id=service_id_by_adapter[adapter_id],
                adapter_id=adapter_id,
                provider_id=provider.provider_id if provider is not None else None,
                dependency_ids=dependency_ids,
                startup_order=position[adapter_id],
                metadata=deepcopy(adapter.metadata),
            )
        )
        for dep in adapter.dependencies:
            if dep in adapters:
                dependencies.append(
                    CompositionDependency(
                        source_service=service_id_by_adapter[adapter_id],
                        target_service=service_id_by_adapter[dep],
                        required=True,
                    )
                )
        for dep in adapter.optional_dependencies:
            if dep in adapters:
                dependencies.append(
                    CompositionDependency(
                        source_service=service_id_by_adapter[adapter_id],
                        target_service=service_id_by_adapter[dep],
                        required=False,
                    )
                )

    ordered_services = tuple(services)
    ordered_dependencies = tuple(sorted(dependencies, key=lambda d: (d.source_service, d.target_service, d.required)))
    return CompositionPlan(
        services=ordered_services,
        dependencies=ordered_dependencies,
        startup_order=tuple(service.service_id for service in ordered_services),
        summary=_build_summary(ordered_services, ordered_dependencies),
    )


def compose_service(
    adapter_registry: AdapterRegistry,
    provider_registry: ProviderRegistry,
    adapter_id: str,
) -> CompositionService:
    """Compose a single registered adapter into a service.

    Raises :class:`UnresolvedCompositionError` when a required dependency or a
    provider is missing for the adapter.
    """
    adapter = adapter_registry.get(adapter_id)
    for dep in adapter.dependencies:
        if not adapter_registry.contains(dep):
            raise UnresolvedCompositionError(
                f"adapter {adapter_id!r} requires missing dependency {dep!r}."
            )
    provider = _resolve_provider(provider_registry, adapter)
    dependency_ids = tuple(
        _service_id(dep) for dep in _dependencies_for(adapter_registry, adapter)
    )
    return CompositionService(
        service_id=_service_id(adapter_id),
        adapter_id=adapter_id,
        provider_id=provider.provider_id if provider is not None else None,
        dependency_ids=dependency_ids,
        startup_order=0,
        metadata=deepcopy(adapter.metadata),
    )


def startup_plan(
    adapter_registry: AdapterRegistry, provider_registry: ProviderRegistry
) -> tuple[str, ...]:
    """Return the deterministic startup order of service ids for a plan."""
    return compose(adapter_registry, provider_registry).startup_order


def validate_plan(plan: CompositionPlan | None) -> ValidationResult:
    """Validate a composition plan without raising.

    Checks that every service is structurally complete, dependency references
    resolve, the startup order is a valid deterministic topological order, and
    the summary is consistent with the plan contents.
    """
    if plan is None:
        return ValidationResult.fail(
            ValidationIssue("missing_plan", "CompositionPlan must not be null.")
        )

    issues: list[ValidationIssue] = []
    service_ids = [s.service_id for s in plan.services]

    if len(set(service_ids)) != len(service_ids):
        issues.append(
            ValidationIssue(
                "duplicate_service_id", "plan services must have unique service ids."
            )
        )

    service_id_set = set(service_ids)
    for service in plan.services:
        if not service.service_id or not service.adapter_id:
            issues.append(
                ValidationIssue(
                    "missing_service_reference",
                    "every service must define service_id and adapter_id.",
                )
            )
        for dependency_id in service.dependency_ids:
            if dependency_id not in service_id_set:
                issues.append(
                    ValidationIssue(
                        "invalid_dependency_reference",
                        f"service {service.service_id!r} references unknown "
                        f"dependency {dependency_id!r}.",
                    )
                )

    for dependency in plan.dependencies:
        if dependency.source_service not in service_id_set:
            issues.append(
                ValidationIssue(
                    "invalid_dependency_source",
                    f"dependency source {dependency.source_service!r} is not a service.",
                )
            )
        if dependency.target_service not in service_id_set:
            issues.append(
                ValidationIssue(
                    "invalid_dependency_target",
                    f"dependency target {dependency.target_service!r} is not a service.",
                )
            )

    if sorted(plan.startup_order) != sorted(service_ids) or len(
        set(plan.startup_order)
    ) != len(plan.startup_order):
        issues.append(
            ValidationIssue(
                "invalid_startup_order",
                "startup_order must list every service id exactly once.",
            )
        )
    else:
        positions = {
            service_id: index for index, service_id in enumerate(plan.startup_order)
        }
        for dependency in plan.dependencies:
            if (
                dependency.source_service in positions
                and dependency.target_service in positions
                and positions[dependency.source_service]
                < positions[dependency.target_service]
            ):
                issues.append(
                    ValidationIssue(
                        "startup_order_violation",
                        f"service {dependency.source_service!r} must start after "
                        f"dependency {dependency.target_service!r}.",
                    )
                )

    derived = _build_summary(plan.services, plan.dependencies)
    if plan.summary is not None:
        if plan.summary.service_count != derived.service_count:
            issues.append(
                ValidationIssue(
                    "summary_inconsistent", "summary.service_count is inconsistent."
                )
            )
        if plan.summary.adapter_count != derived.adapter_count:
            issues.append(
                ValidationIssue(
                    "summary_inconsistent", "summary.adapter_count is inconsistent."
                )
            )
        if plan.summary.dependency_count != derived.dependency_count:
            issues.append(
                ValidationIssue(
                    "summary_inconsistent", "summary.dependency_count is inconsistent."
                )
            )
        if plan.summary.provider_count != derived.provider_count:
            issues.append(
                ValidationIssue(
                    "summary_inconsistent", "summary.provider_count is inconsistent."
                )
            )
        if plan.summary.startup_stages != derived.startup_stages:
            issues.append(
                ValidationIssue(
                    "summary_inconsistent", "summary.startup_stages is inconsistent."
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
