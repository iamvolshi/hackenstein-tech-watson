"""ERIE Application Runtime.

The Application Runtime is the seventh executable Platform service. It consumes
a hosted application (:class:`erie.platform.host.ApplicationHost`) and a
bootstrapped Platform (:class:`erie.platform.bootstrap.BootstrappedPlatform`)
and produces deterministic application runtime contexts.

The Application Runtime answers one question: given a hosted application and a
bootstrapped Platform, what immutable runtime context represents that
application's execution environment?

The runtime binds. It never executes applications, never invokes providers,
never executes workflows, never performs dependency injection, and never
performs infrastructure work. The Application Runtime owns runtime metadata
only — it never owns Engine or Runtime objects, it references them.

Lifecycle model:

  - States: ``created``, ``bound``, ``ready``, ``active``, ``paused``,
    ``stopped``.
  - Allowed transitions: ``created -> bound|stopped``, ``bound -> ready|stopped``,
    ``ready -> active|stopped``, ``active -> paused|stopped``,
    ``paused -> active``. ``stopped`` is terminal and never regressed.

Identity strategy:

  - ``runtime_id = "application_runtime_" + sha256(application_id + "|" + platform_id + "|" + schema_version)[:16]``
  - ``context_id = "runtime_context_" + sha256(runtime_id + "|" + session_id)[:16]``
  - ``binding_id = "binding_" + sha256(service_id + "|" + runtime_id)[:16]``
  - No UUIDs, no timestamps, no randomness.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.platform.bootstrap import BootstrappedPlatform
from erie.platform.composer import SERVICE_PREFIX
from erie.platform.exceptions import (
    RuntimeBindingError,
    RuntimeValidationError,
    UnknownHostedApplicationError,
)
from erie.platform.host import ApplicationHost, canonical_host_id
from erie.platform.identity import (
    SCHEMA_VERSION,
    SEPARATOR,
    is_adapter_id,
    is_platform_id,
    is_provider_id,
)
from erie.platform.validation import ValidationIssue, ValidationResult
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "ApplicationRuntime",
    "RuntimeBinding",
    "RuntimeContext",
    "RuntimeLifecycle",
    "RuntimeLifecycleState",
    "RuntimeSummary",
    "bind_service",
    "canonical_binding_id",
    "canonical_runtime_context_id",
    "canonical_runtime_id",
    "create_runtime",
    "unbind_service",
]

APPLICATION_RUNTIME_PREFIX = "application_runtime_"
RUNTIME_CONTEXT_PREFIX = "runtime_context_"
BINDING_PREFIX = "binding_"

SESSION_PREFIX = "session_"
WORKFLOW_PREFIX = "workflow_"
STRATEGY_PREFIX = "strategy_"
OBJECTIVE_PREFIX = "objective_"


class RuntimeLifecycleState(StrEnum):
    """Semantic lifecycle states of one application runtime."""

    CREATED = "created"
    BOUND = "bound"
    READY = "ready"
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"


_TRANSITIONS: dict[RuntimeLifecycleState, frozenset[RuntimeLifecycleState]] = {
    RuntimeLifecycleState.CREATED: frozenset(
        {RuntimeLifecycleState.BOUND, RuntimeLifecycleState.STOPPED}
    ),
    RuntimeLifecycleState.BOUND: frozenset(
        {RuntimeLifecycleState.READY, RuntimeLifecycleState.STOPPED}
    ),
    RuntimeLifecycleState.READY: frozenset(
        {RuntimeLifecycleState.ACTIVE, RuntimeLifecycleState.STOPPED}
    ),
    RuntimeLifecycleState.ACTIVE: frozenset(
        {RuntimeLifecycleState.PAUSED, RuntimeLifecycleState.STOPPED}
    ),
    RuntimeLifecycleState.PAUSED: frozenset({RuntimeLifecycleState.ACTIVE}),
    RuntimeLifecycleState.STOPPED: frozenset(),
}


def allowed_transitions(
    state: RuntimeLifecycleState,
) -> tuple[RuntimeLifecycleState, ...]:
    """Return the states reachable from ``state``, sorted deterministically."""
    return tuple(sorted(_TRANSITIONS[state], key=lambda s: s.value))


def can_transition(
    source: RuntimeLifecycleState, target: RuntimeLifecycleState
) -> bool:
    """Return whether ``source -> target`` is an allowed transition."""
    return target in _TRANSITIONS[source]


def is_terminal(state: RuntimeLifecycleState) -> bool:
    """Return whether ``state`` is terminal (never regressed)."""
    return state == RuntimeLifecycleState.STOPPED


@dataclass(frozen=True)
class RuntimeLifecycle:
    """The deterministic lifecycle of one application runtime."""

    state: RuntimeLifecycleState
    allowed_transitions: tuple[RuntimeLifecycleState, ...] = field(
        default_factory=tuple
    )

    @classmethod
    def for_state(
        cls, state: RuntimeLifecycleState
    ) -> RuntimeLifecycle:
        return cls(state=state, allowed_transitions=allowed_transitions(state))

    def can_transition(self, target: RuntimeLifecycleState) -> bool:
        return target in self.allowed_transitions

    @property
    def is_terminal(self) -> bool:
        return is_terminal(self.state)


@dataclass(frozen=True)
class RuntimeContext:
    """The application execution context: references only, no copies."""

    context_id: str
    session_id: str
    workflow_ids: tuple[str, ...] = ()
    strategy_id: str | None = None
    objective_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RuntimeBinding:
    """One descriptive runtime service binding: never instantiated."""

    binding_id: str
    service_id: str
    adapter_id: str
    provider_id: str | None
    active: bool = True


@dataclass(frozen=True)
class RuntimeSummary:
    """Derived, deterministic counts for an application runtime."""

    binding_count: int
    active_binding_count: int
    workflow_count: int
    current_state: RuntimeLifecycleState


@dataclass(frozen=True)
class ApplicationRuntime:
    """One immutable application runtime: references only, no objects."""

    runtime_id: str
    host_id: str
    platform_id: str
    application_id: str
    context: RuntimeContext
    bindings: tuple[RuntimeBinding, ...] = field(default_factory=tuple)
    lifecycle: RuntimeLifecycle = field(
        default_factory=lambda: RuntimeLifecycle.for_state(
            RuntimeLifecycleState.CREATED
        )
    )
    summary: RuntimeSummary | None = None


def canonical_runtime_id(application_id: str, platform_id: str) -> str:
    """Deterministic runtime id from application id + platform id + schema."""
    payload = (
        f"{application_id}{SEPARATOR}{platform_id}{SEPARATOR}{SCHEMA_VERSION}"
    )
    return f"{APPLICATION_RUNTIME_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_runtime_context_id(runtime_id: str, session_id: str) -> str:
    """Deterministic context id from runtime id + session id."""
    payload = f"{runtime_id}{SEPARATOR}{session_id}"
    return f"{RUNTIME_CONTEXT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_binding_id(service_id: str, runtime_id: str) -> str:
    """Deterministic binding id from service id + runtime id."""
    payload = f"{service_id}{SEPARATOR}{runtime_id}"
    return f"{BINDING_PREFIX}{_truncate(_sha256_hex(payload))}"


def _summary(
    bindings: tuple[RuntimeBinding, ...],
    workflow_ids: tuple[str, ...],
    current_state: RuntimeLifecycleState,
) -> RuntimeSummary:
    return RuntimeSummary(
        binding_count=len(bindings),
        active_binding_count=sum(1 for binding in bindings if binding.active),
        workflow_count=len(workflow_ids),
        current_state=current_state,
    )


def _rebuild(
    runtime: ApplicationRuntime,
    bindings: tuple[RuntimeBinding, ...],
    lifecycle: RuntimeLifecycle,
) -> ApplicationRuntime:
    return ApplicationRuntime(
        runtime_id=runtime.runtime_id,
        host_id=runtime.host_id,
        platform_id=runtime.platform_id,
        application_id=runtime.application_id,
        context=runtime.context,
        bindings=bindings,
        lifecycle=lifecycle,
        summary=_summary(
            bindings, runtime.context.workflow_ids, lifecycle.state
        ),
    )


def _find_binding(
    runtime: ApplicationRuntime, binding_id: str
) -> RuntimeBinding:
    for binding in runtime.bindings:
        if binding.binding_id == binding_id:
            return binding
    raise RuntimeBindingError(
        f"binding {binding_id!r} is not bound to this runtime."
    )


def create_runtime(
    host: ApplicationHost,
    application_id: str,
    session_id: str,
    *,
    workflow_ids: tuple[str, ...] = (),
    strategy_id: str | None = None,
    objective_ids: tuple[str, ...] = (),
    metadata: dict[str, Any] | None = None,
) -> ApplicationRuntime:
    """Create an application runtime for a hosted application.

    Raises :class:`RuntimeValidationError` for missing or empty ids and
    :class:`UnknownHostedApplicationError` when the application is not hosted
    on the host. The runtime starts in the ``created`` state with no bindings.
    """
    normalized_id = str(application_id).strip() if application_id else ""
    if not normalized_id:
        raise RuntimeValidationError("application_id is required.")
    normalized_session = str(session_id).strip() if session_id else ""
    if not normalized_session:
        raise RuntimeValidationError("session_id is required.")
    if not any(
        hosted.application_id == normalized_id
        for hosted in host.applications
    ):
        raise UnknownHostedApplicationError(
            f"application {normalized_id!r} is not hosted on this platform."
        )
    runtime_id = canonical_runtime_id(normalized_id, host.platform_id)
    context_id = canonical_runtime_context_id(runtime_id, normalized_session)
    context = RuntimeContext(
        context_id=context_id,
        session_id=normalized_session,
        workflow_ids=tuple(workflow_ids),
        strategy_id=strategy_id,
        objective_ids=tuple(objective_ids),
        metadata=deepcopy(metadata or {}),
    )
    lifecycle = RuntimeLifecycle.for_state(RuntimeLifecycleState.CREATED)
    bindings: tuple[RuntimeBinding, ...] = ()
    return ApplicationRuntime(
        runtime_id=runtime_id,
        host_id=host.host_id,
        platform_id=host.platform_id,
        application_id=normalized_id,
        context=context,
        bindings=bindings,
        lifecycle=lifecycle,
        summary=_summary(bindings, context.workflow_ids, lifecycle.state),
    )


def bind_service(
    runtime: ApplicationRuntime,
    platform: BootstrappedPlatform,
    service_id: str,
    *,
    active: bool = True,
) -> ApplicationRuntime:
    """Bind one bootstrapped service to a runtime, returning a new runtime.

    The binding is descriptive: it references the service's adapter and
    provider without instantiating anything. Raises
    :class:`RuntimeValidationError` for terminal runtimes or platform
    mismatches and :class:`RuntimeBindingError` for unknown or duplicate
    services.
    """
    if runtime.lifecycle.is_terminal:
        raise RuntimeValidationError(
            "cannot bind a stopped runtime."
        )
    if platform.platform_id != runtime.platform_id:
        raise RuntimeValidationError(
            "platform_id of the bootstrapped platform must match the runtime."
        )
    normalized = str(service_id).strip() if service_id else ""
    if not normalized:
        raise RuntimeValidationError("service_id is required.")
    service = next(
        (
            candidate
            for candidate in platform.bootstrap_graph.services
            if candidate.service_id == normalized
        ),
        None,
    )
    if service is None:
        raise RuntimeBindingError(
            f"service {normalized!r} is not in the bootstrapped platform."
        )
    if any(binding.service_id == normalized for binding in runtime.bindings):
        raise RuntimeBindingError(
            f"service {normalized!r} is already bound to this runtime."
        )
    binding = RuntimeBinding(
        binding_id=canonical_binding_id(normalized, runtime.runtime_id),
        service_id=normalized,
        adapter_id=service.adapter_id,
        provider_id=service.provider_id,
        active=bool(active),
    )
    return _rebuild(runtime, runtime.bindings + (binding,), runtime.lifecycle)


def unbind_service(
    runtime: ApplicationRuntime, binding_id: str
) -> ApplicationRuntime:
    """Unbind a service from a runtime, returning a new runtime.

    Raises :class:`RuntimeValidationError` for terminal runtimes and
    :class:`RuntimeBindingError` for unknown binding ids.
    """
    if runtime.lifecycle.is_terminal:
        raise RuntimeValidationError(
            "cannot unbind a stopped runtime."
        )
    _find_binding(runtime, binding_id)
    bindings = tuple(
        binding
        for binding in runtime.bindings
        if binding.binding_id != binding_id
    )
    return _rebuild(runtime, bindings, runtime.lifecycle)


def change_state(
    runtime: ApplicationRuntime, new_state: RuntimeLifecycleState
) -> ApplicationRuntime:
    """Transition a runtime, returning a new runtime.

    Raises :class:`RuntimeValidationError` for disallowed transitions.
    """
    if not can_transition(runtime.lifecycle.state, new_state):
        raise RuntimeValidationError(
            f"cannot transition from {runtime.lifecycle.state.value} to "
            f"{new_state.value}."
        )
    return _rebuild(
        runtime, runtime.bindings, RuntimeLifecycle.for_state(new_state)
    )


def derive_summary(runtime: ApplicationRuntime) -> RuntimeSummary:
    """Derive the runtime summary from the current state."""
    return _summary(
        runtime.bindings, runtime.context.workflow_ids, runtime.lifecycle.state
    )


def validate(runtime: ApplicationRuntime | None) -> ValidationResult:
    """Validate a runtime without raising.

    Checks deterministic identity, unique bindings, valid service references,
    lifecycle consistency, platform consistency, host consistency, and
    summary consistency.
    """
    if runtime is None:
        return ValidationResult.fail(
            ValidationIssue("missing_runtime", "ApplicationRuntime must not be null.")
        )

    issues: list[ValidationIssue] = []

    expected_runtime_id = canonical_runtime_id(
        runtime.application_id, runtime.platform_id
    )
    if runtime.runtime_id != expected_runtime_id:
        issues.append(
            ValidationIssue(
                "runtime_id_mismatch",
                f"runtime_id {runtime.runtime_id!r} does not match deterministic "
                f"id {expected_runtime_id!r}.",
            )
        )

    if not runtime.platform_id or not is_platform_id(runtime.platform_id):
        issues.append(
            ValidationIssue(
                "invalid_platform_reference",
                "platform_id must be a 'platform_' id.",
            )
        )

    expected_host_id = canonical_host_id(runtime.platform_id)
    if runtime.host_id != expected_host_id:
        issues.append(
            ValidationIssue(
                "host_id_mismatch",
                f"host_id {runtime.host_id!r} does not match the deterministic "
                f"host id {expected_host_id!r} for this platform.",
            )
        )

    if not runtime.application_id or not str(runtime.application_id).strip():
        issues.append(
            ValidationIssue(
                "missing_application_reference",
                "application_id must be non-empty.",
            )
        )

    context = runtime.context
    expected_context_id = canonical_runtime_context_id(
        runtime.runtime_id, context.session_id
    )
    if context.context_id != expected_context_id:
        issues.append(
            ValidationIssue(
                "context_id_mismatch",
                f"context_id {context.context_id!r} does not match deterministic "
                f"id {expected_context_id!r}.",
            )
        )
    if not context.session_id or not context.session_id.startswith(SESSION_PREFIX):
        issues.append(
            ValidationIssue(
                "invalid_session_reference",
                "context.session_id must be a 'session_' id.",
            )
        )
    for workflow_id in context.workflow_ids:
        if not workflow_id.startswith(WORKFLOW_PREFIX):
            issues.append(
                ValidationIssue(
                    "invalid_workflow_reference",
                    "context.workflow_ids must be 'workflow_' ids.",
                )
            )
    if context.strategy_id is not None and not context.strategy_id.startswith(
        STRATEGY_PREFIX
    ):
        issues.append(
            ValidationIssue(
                "invalid_strategy_reference",
                "context.strategy_id must be a 'strategy_' id.",
            )
        )
    for objective_id in context.objective_ids:
        if not objective_id.startswith(OBJECTIVE_PREFIX):
            issues.append(
                ValidationIssue(
                    "invalid_objective_reference",
                    "context.objective_ids must be 'objective_' ids.",
                )
            )

    binding_ids: set[str] = set()
    service_ids: set[str] = set()
    for binding in runtime.bindings:
        expected_binding_id = canonical_binding_id(
            binding.service_id, runtime.runtime_id
        )
        if binding.binding_id != expected_binding_id:
            issues.append(
                ValidationIssue(
                    "binding_id_mismatch",
                    f"binding for service {binding.service_id!r} has an "
                    "incorrect binding_id.",
                )
            )
        if binding.binding_id in binding_ids:
            issues.append(
                ValidationIssue(
                    "duplicate_binding",
                    f"duplicate binding {binding.binding_id!r}.",
                )
            )
        binding_ids.add(binding.binding_id)
        if binding.service_id in service_ids:
            issues.append(
                ValidationIssue(
                    "duplicate_service_binding",
                    f"service {binding.service_id!r} is bound more than once.",
                )
            )
        service_ids.add(binding.service_id)
        if not binding.service_id.startswith(SERVICE_PREFIX):
            issues.append(
                ValidationIssue(
                    "invalid_service_reference",
                    f"binding for {binding.service_id!r} must reference a "
                    "'service_' id.",
                )
            )
        if not is_adapter_id(binding.adapter_id):
            issues.append(
                ValidationIssue(
                    "invalid_adapter_reference",
                    f"binding {binding.binding_id!r} must reference an "
                    "'adapter_' id.",
                )
            )
        if binding.provider_id is not None and not is_provider_id(
            binding.provider_id
        ):
            issues.append(
                ValidationIssue(
                    "invalid_provider_reference",
                    f"binding {binding.binding_id!r} must reference a "
                    "'provider_' id.",
                )
            )

    if runtime.lifecycle.allowed_transitions != allowed_transitions(
        runtime.lifecycle.state
    ):
        issues.append(
            ValidationIssue(
                "lifecycle_inconsistent",
                "runtime lifecycle transitions are inconsistent.",
            )
        )

    derived = derive_summary(runtime)
    if runtime.summary is None or runtime.summary != derived:
        issues.append(
            ValidationIssue(
                "summary_inconsistent",
                "ApplicationRuntime.summary must match the derived summary.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
