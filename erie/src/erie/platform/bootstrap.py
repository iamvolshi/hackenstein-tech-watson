"""ERIE Runtime Bootstrap.

The Runtime Bootstrap is the fifth executable Platform service. It consumes a
validated :class:`erie.platform.composer.CompositionPlan` and produces an
in-memory, immutable, bootstrapped Platform instance.

The bootstrap answers one question: given a valid composition plan, what
immutable runtime service graph should exist? It constructs the graph and
never executes anything.

Bootstrap constructs. Bootstrap never instantiates adapters or providers,
never invokes providers, never schedules runtime work, never performs
dependency injection, and never touches infrastructure.

Construction model:

  - Each plan service becomes a :class:`BootstrappedService` carrying its
    ``service_id``, ``adapter_id``, optional ``provider_id``,
    ``dependency_ids``, and a ``startup_stage``.
  - The :class:`BootstrapGraph` holds the constructed services, the plan's
    dependency edges, and the plan's startup order verbatim.
  - The :class:`BootstrappedPlatform` references its plan and graph and owns a
    derived :class:`BootstrapSummary`; it never owns Engine or Runtime objects.

Ordering model:

  - Startup stages are derived from the plan's dependency edges while walking
    the plan's existing service order, so stages group the composer's order
    into waves. The bootstrap never reorders services and never recomputes
    dependency ordering.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from erie.platform.composer import (
    CompositionDependency,
    CompositionPlan,
)
from erie.platform.exceptions import (
    BootstrapValidationError,
    IncompleteBootstrapError,
)
from erie.platform.identity import (
    PLATFORM_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
)
from erie.platform.validation import ValidationIssue, ValidationResult
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "BootstrapGraph",
    "BootstrapSummary",
    "BootstrappedPlatform",
    "BootstrappedService",
    "bootstrap",
    "bootstrap_service",
    "derive_summary",
    "verify_graph",
]


@dataclass(frozen=True)
class BootstrappedService:
    """One constructed platform service: references only, no live instances."""

    service_id: str
    adapter_id: str
    provider_id: str | None
    dependency_ids: tuple[str, ...] = ()
    startup_stage: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BootstrapGraph:
    """The immutable constructed service graph for a platform."""

    services: tuple[BootstrappedService, ...] = field(default_factory=tuple)
    dependency_edges: tuple[CompositionDependency, ...] = field(default_factory=tuple)
    startup_order: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class BootstrapSummary:
    """Derived, deterministic counts for a bootstrapped platform."""

    service_count: int
    startup_stage_count: int
    dependency_count: int
    provider_count: int
    adapter_count: int


@dataclass(frozen=True)
class BootstrappedPlatform:
    """One complete bootstrapped Platform: references only."""

    platform_id: str
    composition_plan: CompositionPlan
    bootstrap_graph: BootstrapGraph
    summary: BootstrapSummary


def _platform_id(startup_order: tuple[str, ...]) -> str:
    """Deterministic platform id derived from the plan's service set."""
    payload = SEPARATOR.join(sorted(startup_order)) + SEPARATOR + str(SCHEMA_VERSION)
    return f"{PLATFORM_PREFIX}{_truncate(_sha256_hex(payload))}"


def _stage_map(plan: CompositionPlan) -> dict[str, int]:
    """Startup stage per service, walking the plan's existing order."""
    service_ids = {service.service_id for service in plan.services}
    stages: dict[str, int] = {}
    for service in plan.services:
        stage = 0
        for dependency_id in service.dependency_ids:
            if dependency_id in service_ids:
                stage = max(stage, stages.get(dependency_id, -1) + 1)
        stages[service.service_id] = stage
    return stages


def derive_summary(plan: CompositionPlan) -> BootstrapSummary:
    """Derive the bootstrap summary from a plan without constructing."""
    services = plan.services
    providers = {s.provider_id for s in services if s.provider_id is not None}
    adapters = {s.adapter_id for s in services}
    stages = _stage_map(plan)
    stage_count = max(stages.values()) + 1 if stages else 0
    return BootstrapSummary(
        service_count=len(services),
        startup_stage_count=stage_count,
        dependency_count=len(plan.dependencies),
        provider_count=len(providers),
        adapter_count=len(adapters),
    )


def verify_graph(plan: CompositionPlan | None) -> ValidationResult:
    """Verify a plan yields a complete bootstrap graph without raising.

    Checks unique services, dependency resolution, graph completeness,
    startup-order consistency, and summary consistency.
    """
    if plan is None:
        return ValidationResult.fail(
            ValidationIssue("missing_plan", "CompositionPlan must not be null.")
        )

    issues: list[ValidationIssue] = []
    service_ids = [service.service_id for service in plan.services]

    if len(set(service_ids)) != len(service_ids):
        issues.append(
            ValidationIssue(
                "duplicate_service", "plan services must have unique service ids."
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
                        "unresolved_dependency",
                        f"service {service.service_id!r} references unknown "
                        f"dependency {dependency_id!r}.",
                    )
                )

    for edge in plan.dependencies:
        if edge.source_service not in service_id_set:
            issues.append(
                ValidationIssue(
                    "invalid_dependency_edge",
                    f"dependency source {edge.source_service!r} is not a service.",
                )
            )
        if edge.target_service not in service_id_set:
            issues.append(
                ValidationIssue(
                    "invalid_dependency_edge",
                    f"dependency target {edge.target_service!r} is not a service.",
                )
            )

    if sorted(plan.startup_order) != sorted(service_ids) or len(
        set(plan.startup_order)
    ) != len(plan.startup_order):
        issues.append(
            ValidationIssue(
                "incomplete_startup_order",
                "startup_order must list every service id exactly once.",
            )
        )
    else:
        positions = {
            service_id: index for index, service_id in enumerate(plan.startup_order)
        }
        for edge in plan.dependencies:
            if (
                edge.source_service in positions
                and edge.target_service in positions
                and positions[edge.source_service] < positions[edge.target_service]
            ):
                issues.append(
                    ValidationIssue(
                        "startup_order_violation",
                        f"service {edge.source_service!r} must start after "
                        f"dependency {edge.target_service!r}.",
                    )
                )

    if plan.summary is not None:
        derived = derive_summary(plan)
        for name, value, expected in (
            ("service_count", derived.service_count, plan.summary.service_count),
            ("adapter_count", derived.adapter_count, plan.summary.adapter_count),
            (
                "dependency_count",
                derived.dependency_count,
                plan.summary.dependency_count,
            ),
            ("provider_count", derived.provider_count, plan.summary.provider_count),
            (
                "startup_stage_count",
                derived.startup_stage_count,
                plan.summary.startup_stages,
            ),
        ):
            if value != expected:
                issues.append(
                    ValidationIssue(
                        "summary_inconsistent",
                        f"summary.{name} is inconsistent.",
                    )
                )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def bootstrap_service(
    plan: CompositionPlan, service_id: str
) -> BootstrappedService:
    """Construct one service from a plan.

    Raises :class:`BootstrapValidationError` when the service is not in the plan
    and :class:`IncompleteBootstrapError` when the plan omits the service from
    its startup order.
    """
    service = next(
        (s for s in plan.services if s.service_id == service_id), None
    )
    if service is None:
        raise BootstrapValidationError(
            f"service {service_id!r} is not in the plan."
        )
    stages = _stage_map(plan)
    if service_id not in stages:
        raise IncompleteBootstrapError(
            f"service {service_id!r} is missing from the startup order."
        )
    return BootstrappedService(
        service_id=service.service_id,
        adapter_id=service.adapter_id,
        provider_id=service.provider_id,
        dependency_ids=tuple(service.dependency_ids),
        startup_stage=stages[service_id],
        metadata=deepcopy(service.metadata),
    )


def bootstrap(plan: CompositionPlan) -> BootstrappedPlatform:
    """Construct an immutable bootstrapped Platform from a validated plan.

    The plan is verified first; an invalid or incomplete plan raises
    :class:`IncompleteBootstrapError`.
    """
    result = verify_graph(plan)
    if not result.valid:
        message = result.issues[0].message if result.issues else "plan failed verification."
        raise IncompleteBootstrapError(
            f"cannot bootstrap an incomplete plan: {message}"
        )
    services = tuple(
        bootstrap_service(plan, service.service_id) for service in plan.services
    )
    graph = BootstrapGraph(
        services=services,
        dependency_edges=plan.dependencies,
        startup_order=plan.startup_order,
    )
    return BootstrappedPlatform(
        platform_id=_platform_id(plan.startup_order),
        composition_plan=plan,
        bootstrap_graph=graph,
        summary=derive_summary(plan),
    )
