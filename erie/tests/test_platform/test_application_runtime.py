"""Tests for the Application Runtime — the seventh executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.application_runtime import (
    ApplicationRuntime,
    RuntimeBinding,
    RuntimeContext,
    RuntimeLifecycle,
    RuntimeLifecycleState,
    RuntimeSummary,
    allowed_transitions,
    bind_service,
    can_transition,
    canonical_binding_id,
    canonical_runtime_context_id,
    canonical_runtime_id,
    change_state,
    create_runtime,
    derive_summary,
    is_terminal,
    unbind_service,
    validate,
)
from erie.platform.bootstrap import (
    BootstrappedPlatform,
    bootstrap,
)
from erie.platform.composer import compose
from erie.platform.exceptions import (
    ApplicationRuntimeError,
    PlatformError,
    RuntimeBindingError,
    RuntimeValidationError,
    UnknownHostedApplicationError,
)
from erie.platform.host import ApplicationHost, create_host, host_application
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
) -> None:
    registry.register(
        AdapterRegistration(
            adapter_id=adapter_id,
            adapter_type=adapter_type,
            adapter_name=name,
            version=version,
            capabilities=capabilities,
        )
    )


def make_platform(
    adapter_ids: tuple[str, ...] = ("adapter_a", "adapter_b"),
) -> BootstrappedPlatform:
    adapters = AdapterRegistry()
    for adapter_id in adapter_ids:
        add_adapter(adapters, adapter_id)
    plan = compose(adapters, ProviderRegistry())
    return bootstrap(plan)


def make_platform_with_provider() -> BootstrappedPlatform:
    adapters = AdapterRegistry()
    add_adapter(
        adapters, "adapter_llm", capabilities=("chat",), adapter_type=AdapterType.PROVIDER
    )
    providers = ProviderRegistry()
    providers.register_provider(
        ProviderRegistration(
            provider_id="provider_llm",
            provider_name="test",
            provider_type="llm",
            version="1.0.0",
            capabilities=(ProviderCapability("chat"),),
        )
    )
    return bootstrap(compose(adapters, providers))


def hosted(platform: BootstrappedPlatform) -> ApplicationHost:
    host = create_host(platform.platform_id)
    return host_application(host, "application_x")


def runtime_id_of(host: ApplicationHost) -> str:
    return canonical_runtime_id("application_x", host.platform_id)


class TestCreateRuntime:
    def test_create_runtime(self) -> None:
        platform = make_platform()
        host = hosted(platform)
        runtime = create_runtime(host, "application_x", "session_1")
        assert isinstance(runtime, ApplicationRuntime)
        assert runtime.runtime_id == runtime_id_of(host)
        assert runtime.runtime_id.startswith("application_runtime_")
        assert runtime.host_id == host.host_id
        assert runtime.platform_id == platform.platform_id
        assert runtime.application_id == "application_x"
        assert runtime.bindings == ()
        assert runtime.lifecycle.state == RuntimeLifecycleState.CREATED
        assert runtime.lifecycle.is_terminal is False

    def test_deterministic_runtime_id(self) -> None:
        platform = make_platform()
        a = create_runtime(hosted(platform), "application_x", "session_1")
        b = create_runtime(hosted(platform), "application_x", "session_1")
        assert a.runtime_id == b.runtime_id
        assert a.runtime_id == canonical_runtime_id(
            "application_x", platform.platform_id
        )

    def test_runtime_id_differs_by_application(self) -> None:
        platform = make_platform()
        host = create_host(platform.platform_id)
        host = host_application(host, "application_a")
        host = host_application(host, "application_b")
        a = create_runtime(host, "application_a", "session_1")
        b = create_runtime(host, "application_b", "session_1")
        assert a.runtime_id != b.runtime_id

    def test_runtime_id_differs_by_platform(self) -> None:
        pa = make_platform(("adapter_a",))
        pb = make_platform(("adapter_c",))
        a = create_runtime(hosted(pa), "application_x", "session_1")
        b = create_runtime(hosted(pb), "application_x", "session_1")
        assert a.runtime_id != b.runtime_id

    def test_empty_application_id_raises(self) -> None:
        platform = make_platform()
        with pytest.raises(RuntimeValidationError, match="application_id"):
            create_runtime(hosted(platform), "  ", "session_1")

    def test_empty_session_id_raises(self) -> None:
        platform = make_platform()
        with pytest.raises(RuntimeValidationError, match="session_id"):
            create_runtime(hosted(platform), "application_x", "  ")

    def test_unhosted_application_raises(self) -> None:
        platform = make_platform()
        with pytest.raises(UnknownHostedApplicationError, match="not hosted"):
            create_runtime(hosted(platform), "application_missing", "session_1")

    def test_unhosted_is_platform_error(self) -> None:
        platform = make_platform()
        with pytest.raises(PlatformError):
            create_runtime(hosted(platform), "application_missing", "session_1")

    def test_context_fields(self) -> None:
        platform = make_platform()
        runtime = create_runtime(
            hosted(platform),
            "application_x",
            "session_1",
            workflow_ids=("workflow_1", "workflow_2"),
            strategy_id="strategy_1",
            objective_ids=("objective_1",),
            metadata={"region": "us"},
        )
        context = runtime.context
        assert isinstance(context, RuntimeContext)
        assert context.session_id == "session_1"
        assert context.workflow_ids == ("workflow_1", "workflow_2")
        assert context.strategy_id == "strategy_1"
        assert context.objective_ids == ("objective_1",)
        assert context.metadata == {"region": "us"}

    def test_deterministic_context_id(self) -> None:
        platform = make_platform()
        a = create_runtime(hosted(platform), "application_x", "session_1")
        b = create_runtime(hosted(platform), "application_x", "session_1")
        assert a.context.context_id == b.context.context_id
        assert a.context.context_id == canonical_runtime_context_id(
            a.runtime_id, "session_1"
        )
        assert a.context.context_id.startswith("runtime_context_")

    def test_context_id_differs_by_session(self) -> None:
        platform = make_platform()
        a = create_runtime(hosted(platform), "application_x", "session_1")
        b = create_runtime(hosted(platform), "application_x", "session_2")
        assert a.context.context_id != b.context.context_id

    def test_initial_summary(self) -> None:
        platform = make_platform()
        runtime = create_runtime(
            hosted(platform),
            "application_x",
            "session_1",
            workflow_ids=("workflow_1", "workflow_2"),
        )
        summary = runtime.summary
        assert isinstance(summary, RuntimeSummary)
        assert summary.binding_count == 0
        assert summary.active_binding_count == 0
        assert summary.workflow_count == 2
        assert summary.current_state == RuntimeLifecycleState.CREATED


class TestBindService:
    def service_id(self, platform: BootstrappedPlatform, index: int = 0) -> str:
        return platform.bootstrap_graph.services[index].service_id

    def test_bind_service(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        service_id = self.service_id(platform)
        bound = bind_service(runtime, platform, service_id)
        assert len(bound.bindings) == 1
        binding = bound.bindings[0]
        assert isinstance(binding, RuntimeBinding)
        assert binding.service_id == service_id
        assert binding.binding_id == canonical_binding_id(service_id, runtime.runtime_id)
        assert binding.binding_id.startswith("binding_")
        assert binding.adapter_id.startswith("adapter_")
        assert binding.provider_id is None
        assert binding.active is True

    def test_binding_references_provider(self) -> None:
        platform = make_platform_with_provider()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        service = platform.bootstrap_graph.services[0]
        bound = bind_service(runtime, platform, service.service_id)
        binding = bound.bindings[0]
        assert binding.provider_id == "provider_llm"
        assert binding.adapter_id == "adapter_llm"

    def test_bind_multiple_services(self) -> None:
        platform = make_platform(("adapter_a", "adapter_b"))
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        a_id = self.service_id(platform, 0)
        b_id = self.service_id(platform, 1)
        bound = bind_service(runtime, platform, a_id)
        bound = bind_service(bound, platform, b_id)
        assert len(bound.bindings) == 2
        assert bound.summary.binding_count == 2

    def test_bind_inactive(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(
            runtime, platform, self.service_id(platform), active=False
        )
        assert bound.bindings[0].active is False
        assert bound.summary.active_binding_count == 0

    def test_duplicate_binding_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        service_id = self.service_id(platform)
        bound = bind_service(runtime, platform, service_id)
        with pytest.raises(RuntimeBindingError, match="already bound"):
            bind_service(bound, platform, service_id)

    def test_unknown_service_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(RuntimeBindingError, match="not in the bootstrapped"):
            bind_service(runtime, platform, "service_unknown")

    def test_unknown_service_is_platform_error(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(PlatformError):
            bind_service(runtime, platform, "service_unknown")

    def test_platform_mismatch_raises(self) -> None:
        platform = make_platform(("adapter_a",))
        other = make_platform(("adapter_b",))
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(RuntimeValidationError, match="platform_id"):
            bind_service(runtime, other, self.service_id(other))

    def test_bind_stopped_runtime_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        stopped = change_state(runtime, RuntimeLifecycleState.STOPPED)
        with pytest.raises(RuntimeValidationError, match="stopped"):
            bind_service(stopped, platform, self.service_id(platform))

    def test_empty_service_id_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(RuntimeValidationError, match="service_id"):
            bind_service(runtime, platform, "  ")

    def test_binding_is_descriptive_only(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, self.service_id(platform))
        assert len(bound.bindings) == 1
        assert bound.bindings[0].adapter_id.startswith("adapter_")
        assert not hasattr(bound.bindings[0], "instance")

    def test_original_runtime_unchanged(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, self.service_id(platform))
        assert runtime.bindings == ()
        assert len(bound.bindings) == 1


class TestUnbindService:
    def test_unbind(self) -> None:
        platform = make_platform(("adapter_a", "adapter_b"))
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        a_id = platform.bootstrap_graph.services[0].service_id
        b_id = platform.bootstrap_graph.services[1].service_id
        bound = bind_service(runtime, platform, a_id)
        bound = bind_service(bound, platform, b_id)
        binding_id = bound.bindings[0].binding_id
        unbound = unbind_service(bound, binding_id)
        assert len(unbound.bindings) == 1
        assert unbound.bindings[0].service_id == b_id
        assert unbound.summary.binding_count == 1

    def test_unbind_unknown_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(RuntimeBindingError, match="not bound"):
            unbind_service(runtime, "binding_unknown")

    def test_unbind_stopped_runtime_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        stopped = change_state(runtime, RuntimeLifecycleState.STOPPED)
        with pytest.raises(RuntimeValidationError, match="stopped"):
            unbind_service(stopped, "binding_unknown")

    def test_unbind_all(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(
            runtime, platform, platform.bootstrap_graph.services[0].service_id
        )
        unbound = unbind_service(bound, bound.bindings[0].binding_id)
        assert unbound.bindings == ()
        assert unbound.summary.binding_count == 0

    def test_unbind_keeps_runtime_ids(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(
            runtime, platform, platform.bootstrap_graph.services[0].service_id
        )
        unbound = unbind_service(bound, bound.bindings[0].binding_id)
        assert unbound.runtime_id == runtime.runtime_id
        assert unbound.context == runtime.context
        assert unbound.lifecycle == runtime.lifecycle


class TestLifecycleTransitions:
    def test_transition_table(self) -> None:
        assert can_transition(
            RuntimeLifecycleState.CREATED, RuntimeLifecycleState.BOUND
        )
        assert can_transition(
            RuntimeLifecycleState.CREATED, RuntimeLifecycleState.STOPPED
        )
        assert can_transition(RuntimeLifecycleState.BOUND, RuntimeLifecycleState.READY)
        assert can_transition(
            RuntimeLifecycleState.BOUND, RuntimeLifecycleState.STOPPED
        )
        assert can_transition(RuntimeLifecycleState.READY, RuntimeLifecycleState.ACTIVE)
        assert can_transition(
            RuntimeLifecycleState.READY, RuntimeLifecycleState.STOPPED
        )
        assert can_transition(
            RuntimeLifecycleState.ACTIVE, RuntimeLifecycleState.PAUSED
        )
        assert can_transition(
            RuntimeLifecycleState.ACTIVE, RuntimeLifecycleState.STOPPED
        )
        assert can_transition(
            RuntimeLifecycleState.PAUSED, RuntimeLifecycleState.ACTIVE
        )

    def test_forbidden_transitions(self) -> None:
        assert not can_transition(
            RuntimeLifecycleState.CREATED, RuntimeLifecycleState.READY
        )
        assert not can_transition(
            RuntimeLifecycleState.BOUND, RuntimeLifecycleState.ACTIVE
        )
        assert not can_transition(
            RuntimeLifecycleState.READY, RuntimeLifecycleState.PAUSED
        )
        assert not can_transition(
            RuntimeLifecycleState.PAUSED, RuntimeLifecycleState.READY
        )
        assert not can_transition(
            RuntimeLifecycleState.STOPPED, RuntimeLifecycleState.CREATED
        )
        assert not can_transition(
            RuntimeLifecycleState.STOPPED, RuntimeLifecycleState.READY
        )

    def test_stopped_is_terminal(self) -> None:
        assert is_terminal(RuntimeLifecycleState.STOPPED)
        assert not is_terminal(RuntimeLifecycleState.ACTIVE)
        lifecycle = RuntimeLifecycle.for_state(RuntimeLifecycleState.STOPPED)
        assert lifecycle.is_terminal
        assert lifecycle.allowed_transitions == ()

    def test_lifecycle_allowed_transitions(self) -> None:
        lifecycle = RuntimeLifecycle.for_state(RuntimeLifecycleState.ACTIVE)
        assert lifecycle.state == RuntimeLifecycleState.ACTIVE
        assert set(lifecycle.allowed_transitions) == {
            RuntimeLifecycleState.PAUSED,
            RuntimeLifecycleState.STOPPED,
        }
        assert lifecycle.can_transition(RuntimeLifecycleState.PAUSED)
        assert not lifecycle.can_transition(RuntimeLifecycleState.READY)

    def test_allowed_transitions_sorted(self) -> None:
        states = allowed_transitions(RuntimeLifecycleState.ACTIVE)
        assert states == (
            RuntimeLifecycleState.PAUSED,
            RuntimeLifecycleState.STOPPED,
        )

    def test_change_state_sequence(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        runtime = change_state(runtime, RuntimeLifecycleState.BOUND)
        runtime = change_state(runtime, RuntimeLifecycleState.READY)
        runtime = change_state(runtime, RuntimeLifecycleState.ACTIVE)
        runtime = change_state(runtime, RuntimeLifecycleState.PAUSED)
        runtime = change_state(runtime, RuntimeLifecycleState.ACTIVE)
        runtime = change_state(runtime, RuntimeLifecycleState.STOPPED)
        assert runtime.lifecycle.state == RuntimeLifecycleState.STOPPED
        assert runtime.lifecycle.is_terminal

    def test_change_state_updates_summary(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        active = change_state(
            change_state(change_state(runtime, RuntimeLifecycleState.BOUND), RuntimeLifecycleState.READY),
            RuntimeLifecycleState.ACTIVE,
        )
        assert active.summary.current_state == RuntimeLifecycleState.ACTIVE

    def test_invalid_transition_raises(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(RuntimeValidationError, match="cannot transition"):
            change_state(runtime, RuntimeLifecycleState.ACTIVE)

    def test_invalid_transition_is_platform_error(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(ApplicationRuntimeError):
            change_state(runtime, RuntimeLifecycleState.READY)

    def test_terminal_never_regressed(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        stopped = change_state(runtime, RuntimeLifecycleState.STOPPED)
        with pytest.raises(RuntimeValidationError):
            change_state(stopped, RuntimeLifecycleState.CREATED)
        with pytest.raises(RuntimeValidationError):
            change_state(stopped, RuntimeLifecycleState.BOUND)

    def test_stop_from_each_state(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        stopped = change_state(runtime, RuntimeLifecycleState.STOPPED)
        assert stopped.lifecycle.state == RuntimeLifecycleState.STOPPED
        stopped = change_state(
            change_state(runtime, RuntimeLifecycleState.BOUND),
            RuntimeLifecycleState.STOPPED,
        )
        assert stopped.lifecycle.state == RuntimeLifecycleState.STOPPED
        stopped = change_state(
            change_state(
                change_state(runtime, RuntimeLifecycleState.BOUND),
                RuntimeLifecycleState.READY,
            ),
            RuntimeLifecycleState.STOPPED,
        )
        assert stopped.lifecycle.state == RuntimeLifecycleState.STOPPED
        stopped = change_state(
            change_state(
                change_state(
                    change_state(runtime, RuntimeLifecycleState.BOUND),
                    RuntimeLifecycleState.READY,
                ),
                RuntimeLifecycleState.ACTIVE,
            ),
            RuntimeLifecycleState.STOPPED,
        )
        assert stopped.lifecycle.state == RuntimeLifecycleState.STOPPED


class TestDeriveSummary:
    def test_derive_summary_matches(self) -> None:
        platform = make_platform(("adapter_a", "adapter_b"))
        runtime = create_runtime(
            hosted(platform),
            "application_x",
            "session_1",
            workflow_ids=("workflow_1",),
        )
        assert derive_summary(runtime) == runtime.summary
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        assert derive_summary(bound) == bound.summary
        assert bound.summary.binding_count == 1
        assert bound.summary.active_binding_count == 1
        assert bound.summary.workflow_count == 1

    def test_summary_counts_after_mixed_bindings(self) -> None:
        platform = make_platform(("adapter_a", "adapter_b"))
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        bound = bind_service(
            bound, platform, platform.bootstrap_graph.services[1].service_id, active=False
        )
        summary = bound.summary
        assert summary.binding_count == 2
        assert summary.active_binding_count == 1
        assert summary.current_state == RuntimeLifecycleState.CREATED

    def test_summary_after_unbind(self) -> None:
        platform = make_platform(("adapter_a", "adapter_b"))
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        bound = bind_service(bound, platform, platform.bootstrap_graph.services[1].service_id)
        unbound = unbind_service(bound, bound.bindings[0].binding_id)
        assert unbound.summary.binding_count == 1
        assert derive_summary(unbound) == unbound.summary


class TestValidation:
    def test_valid_runtime(self) -> None:
        platform = make_platform()
        runtime = create_runtime(
            hosted(platform),
            "application_x",
            "session_1",
            workflow_ids=("workflow_1",),
            strategy_id="strategy_1",
            objective_ids=("objective_1",),
        )
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        result = validate(bound)
        assert isinstance(result, ValidationResult)
        assert result.valid
        assert result.issues == ()

    def test_none_runtime(self) -> None:
        result = validate(None)
        assert not result.valid
        assert result.issues[0].code == "missing_runtime"

    def test_runtime_id_mismatch(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id="application_runtime_wrong",
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "runtime_id_mismatch" in codes

    def test_host_id_mismatch(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id="host_wrong",
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "host_id_mismatch" in codes

    def test_invalid_platform_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id="not_a_platform",
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_platform_reference" in codes

    def test_missing_application_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id="  ",
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "missing_application_reference" in codes

    def test_context_id_mismatch(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=RuntimeContext(
                context_id="runtime_context_wrong",
                session_id=runtime.context.session_id,
            ),
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "context_id_mismatch" in codes

    def test_invalid_session_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=RuntimeContext(
                context_id=runtime.context.context_id,
                session_id="not_a_session",
            ),
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_session_reference" in codes

    def test_invalid_workflow_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=RuntimeContext(
                context_id=runtime.context.context_id,
                session_id=runtime.context.session_id,
                workflow_ids=("workflow_1", "not_a_workflow"),
            ),
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_workflow_reference" in codes

    def test_invalid_strategy_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=RuntimeContext(
                context_id=runtime.context.context_id,
                session_id=runtime.context.session_id,
                strategy_id="not_a_strategy",
            ),
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_strategy_reference" in codes

    def test_invalid_objective_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=RuntimeContext(
                context_id=runtime.context.context_id,
                session_id=runtime.context.session_id,
                objective_ids=("objective_1", "not_an_objective"),
            ),
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=runtime.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_objective_reference" in codes

    def test_duplicate_binding(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        duplicated = ApplicationRuntime(
            runtime_id=bound.runtime_id,
            host_id=bound.host_id,
            platform_id=bound.platform_id,
            application_id=bound.application_id,
            context=bound.context,
            bindings=bound.bindings + bound.bindings,
            lifecycle=bound.lifecycle,
            summary=RuntimeSummary(
                binding_count=2,
                active_binding_count=2,
                workflow_count=0,
                current_state=bound.lifecycle.state,
            ),
        )
        codes = {issue.code for issue in validate(duplicated).issues}
        assert "duplicate_binding" in codes
        assert "duplicate_service_binding" in codes

    def test_binding_id_mismatch(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        binding = bound.bindings[0]
        broken = ApplicationRuntime(
            runtime_id=bound.runtime_id,
            host_id=bound.host_id,
            platform_id=bound.platform_id,
            application_id=bound.application_id,
            context=bound.context,
            bindings=(
                RuntimeBinding(
                    binding_id="binding_wrong",
                    service_id=binding.service_id,
                    adapter_id=binding.adapter_id,
                    provider_id=binding.provider_id,
                ),
            ),
            lifecycle=bound.lifecycle,
            summary=bound.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "binding_id_mismatch" in codes

    def test_invalid_service_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=(
                RuntimeBinding(
                    binding_id=canonical_binding_id("not_a_service", runtime.runtime_id),
                    service_id="not_a_service",
                    adapter_id="adapter_1",
                    provider_id=None,
                ),
            ),
            lifecycle=runtime.lifecycle,
            summary=RuntimeSummary(
                binding_count=1,
                active_binding_count=1,
                workflow_count=0,
                current_state=runtime.lifecycle.state,
            ),
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_service_reference" in codes

    def test_invalid_adapter_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        binding = bound.bindings[0]
        broken = ApplicationRuntime(
            runtime_id=bound.runtime_id,
            host_id=bound.host_id,
            platform_id=bound.platform_id,
            application_id=bound.application_id,
            context=bound.context,
            bindings=(
                RuntimeBinding(
                    binding_id=binding.binding_id,
                    service_id=binding.service_id,
                    adapter_id="not_an_adapter",
                    provider_id=binding.provider_id,
                ),
            ),
            lifecycle=bound.lifecycle,
            summary=bound.summary,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_adapter_reference" in codes

    def test_invalid_provider_reference(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=(
                RuntimeBinding(
                    binding_id=canonical_binding_id("service_1", runtime.runtime_id),
                    service_id="service_1",
                    adapter_id="adapter_1",
                    provider_id="not_a_provider",
                ),
            ),
            lifecycle=runtime.lifecycle,
            summary=RuntimeSummary(
                binding_count=1,
                active_binding_count=1,
                workflow_count=0,
                current_state=runtime.lifecycle.state,
            ),
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "invalid_provider_reference" in codes

    def test_lifecycle_inconsistent(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=RuntimeLifecycle(
                state=RuntimeLifecycleState.ACTIVE, allowed_transitions=()
            ),
            summary=RuntimeSummary(
                binding_count=0,
                active_binding_count=0,
                workflow_count=0,
                current_state=RuntimeLifecycleState.ACTIVE,
            ),
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "lifecycle_inconsistent" in codes

    def test_summary_inconsistent(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=RuntimeSummary(
                binding_count=3,
                active_binding_count=1,
                workflow_count=0,
                current_state=RuntimeLifecycleState.CREATED,
            ),
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "summary_inconsistent" in codes

    def test_summary_none_inconsistent(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        broken = ApplicationRuntime(
            runtime_id=runtime.runtime_id,
            host_id=runtime.host_id,
            platform_id=runtime.platform_id,
            application_id=runtime.application_id,
            context=runtime.context,
            bindings=runtime.bindings,
            lifecycle=runtime.lifecycle,
            summary=None,
        )
        codes = {issue.code for issue in validate(broken).issues}
        assert "summary_inconsistent" in codes


class TestEdgeCases:
    def test_bind_then_full_lifecycle(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        bound = bind_service(runtime, platform, platform.bootstrap_graph.services[0].service_id)
        ready = change_state(bound, RuntimeLifecycleState.BOUND)
        ready = change_state(ready, RuntimeLifecycleState.READY)
        stopped = change_state(ready, RuntimeLifecycleState.STOPPED)
        assert stopped.lifecycle.is_terminal
        assert validate(stopped).valid

    def test_models_are_immutable(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        with pytest.raises(AttributeError):
            runtime.bindings = ()  # type: ignore[misc]
        with pytest.raises(AttributeError):
            runtime.context.session_id = "session_2"  # type: ignore[misc]

    def test_deterministic_binding_ids(self) -> None:
        platform = make_platform()
        runtime = create_runtime(hosted(platform), "application_x", "session_1")
        service_id = platform.bootstrap_graph.services[0].service_id
        bound_a = bind_service(runtime, platform, service_id)
        bound_b = bind_service(runtime, platform, service_id)
        assert bound_a.bindings[0].binding_id == bound_b.bindings[0].binding_id

    def test_same_service_different_runtime(self) -> None:
        platform = make_platform(("adapter_a",))
        host = create_host(platform.platform_id)
        host = host_application(host, "application_a")
        host = host_application(host, "application_b")
        ra = create_runtime(host, "application_a", "session_1")
        rb = create_runtime(host, "application_b", "session_1")
        service_id = platform.bootstrap_graph.services[0].service_id
        ba = bind_service(ra, platform, service_id)
        bb = bind_service(rb, platform, service_id)
        assert ba.bindings[0].binding_id != bb.bindings[0].binding_id
