"""ERIE Platform Domain.

The Platform is responsible for turning the frozen ERIE Engine and ERIE Runtime
into an executable software system. The Platform composes — the Runtime models,
and the Engine defines semantics.

  Applications
        |
  Platform
        |
  Runtime v1.0
        |
  ERIE Engine v1.0

The Platform consumes Runtime; Runtime consumes Engine. Neither Runtime nor
Platform modify Engine semantics. A Platform references a Runtime, an Engine,
and registered Applications and Adapters. Platform owns references only.

Identity is deterministic: platform_id = "platform_" + sha256(platform_name +
"|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no
randomness.

Platforms consume the Runtime and the Engine. They do not redefine them. The
Platform layer introduces no dependency injection, service locators, HTTP,
REST, GraphQL, databases, provider SDKs, OpenAI, Anthropic, Gemini, Firebase,
or UI.

Architecture:
  - ``erie.platform`` (this package) — Platform Foundation implementation:
    immutable platform models, deterministic identity, validation, lifecycle
    operations, and abstract ports.
"""

from __future__ import annotations

from erie.platform.application_runtime import (
    ApplicationRuntime,
    RuntimeBinding,
    RuntimeContext,
    RuntimeLifecycle,
    RuntimeLifecycleState,
    RuntimeSummary,
    bind_service,
    canonical_binding_id,
    canonical_runtime_context_id,
    canonical_runtime_id,
    create_runtime,
    unbind_service,
)
from erie.platform.bootstrap import (
    BootstrapGraph,
    BootstrappedPlatform,
    BootstrappedService,
    BootstrapSummary,
    bootstrap,
    bootstrap_service,
    verify_graph,
)
from erie.platform.composer import (
    CompositionDependency,
    CompositionPlan,
    CompositionService,
    CompositionSummary,
    compose,
    compose_service,
    startup_plan,
    validate_plan,
)
from erie.platform.contracts import (
    PlatformIdentityProvider,
    PlatformRegistry,
    PlatformRepository,
    PlatformValidator,
    canonical_platform_id,
    create_platform_for_name,
    get_platform,
    is_platform_id,
    upsert_platform,
)
from erie.platform.exceptions import (
    ApplicationRuntimeError,
    BootstrapError,
    BootstrapValidationError,
    CircularDependencyError,
    CompositionError,
    CompositionValidationError,
    DuplicateAdapterError,
    DuplicateHostedApplicationError,
    DuplicateProviderError,
    HostError,
    HostValidationError,
    IncompleteBootstrapError,
    InvalidAdapterError,
    MissingDependencyError,
    PlatformCompositionError,
    PlatformError,
    PlatformIdentityError,
    PlatformNotFoundError,
    PlatformValidationError,
    ProviderResolutionError,
    RuntimeBindingError,
    RuntimeValidationError,
    UnknownAdapterError,
    UnknownHostedApplicationError,
    UnknownProviderError,
    UnresolvedCompositionError,
)
from erie.platform.host import (
    ApplicationHost,
    ApplicationLifecycle,
    ApplicationState,
    HostedApplication,
    HostSummary,
    can_transition,
    canonical_host_id,
    canonical_hosted_id,
    change_state,
    create_host,
    host_application,
    remove_application,
)
from erie.platform.identity import (
    ADAPTER_PREFIX,
    APPLICATION_PREFIX,
    DELEGATION_PREFIX,
    ENGINE_PREFIX,
    IDENTITY_HASH_LENGTH,
    MESSAGING_PREFIX,
    ORCHESTRATION_PREFIX,
    PERSISTENCE_PREFIX,
    PLATFORM_PREFIX,
    PROVIDER_PREFIX,
    RUNTIME_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    PlatformIdentity,
    is_adapter_id,
    is_application_id,
    is_delegation_id,
    is_engine_id,
    is_messaging_id,
    is_orchestration_id,
    is_persistence_id,
    is_provider_id,
    is_runtime_id,
    normalize_platform_name,
    platform_identity,
)
from erie.platform.lifecycle import (
    compose_services,
    create_identity,
    create_platform,
    derive_summary,
    register_adapter,
    register_application,
    register_provider,
    register_runtime,
    validate,
)
from erie.platform.models import (
    Platform,
    PlatformComposition,
    PlatformConfiguration,
    PlatformSummary,
)
from erie.platform.providers import (
    ProviderCapability,
    ProviderRegistration,
    ProviderRegistry,
    ProviderSelection,
    ProviderSummary,
    ProviderType,
)
from erie.platform.registry import (
    AdapterRegistration,
    AdapterRegistry,
    AdapterType,
)
from erie.platform.resolver import (
    DependencyGraph,
    DependencyNode,
    ResolutionResult,
    ResolutionSummary,
    ResolvedAdapter,
    dependency_graph,
    resolve,
    resolve_one,
    startup_order,
    validate_dependencies,
)
from erie.platform.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_platform,
    validate_platform_composition,
    validate_platform_configuration,
    validate_platform_identity,
    validate_platform_registry,
    validate_platform_summary,
)

__all__ = [
    # Identity
    "PLATFORM_PREFIX",
    "ENGINE_PREFIX",
    "RUNTIME_PREFIX",
    "MESSAGING_PREFIX",
    "DELEGATION_PREFIX",
    "ORCHESTRATION_PREFIX",
    "PERSISTENCE_PREFIX",
    "APPLICATION_PREFIX",
    "ADAPTER_PREFIX",
    "PROVIDER_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "PlatformIdentity",
    "canonical_platform_id",
    "platform_identity",
    "normalize_platform_name",
    "is_platform_id",
    "is_engine_id",
    "is_runtime_id",
    "is_messaging_id",
    "is_delegation_id",
    "is_orchestration_id",
    "is_persistence_id",
    "is_application_id",
    "is_adapter_id",
    "is_provider_id",
    # Models
    "Platform",
    "PlatformConfiguration",
    "PlatformComposition",
    "PlatformRegistry",
    "PlatformSummary",
    # Adapter Registry
    "AdapterRegistry",
    "AdapterRegistration",
    "AdapterType",
    # Dependency Resolver
    "resolve",
    "resolve_one",
    "validate_dependencies",
    "dependency_graph",
    "startup_order",
    "ResolvedAdapter",
    "ResolutionResult",
    "ResolutionSummary",
    "DependencyGraph",
    "DependencyNode",
    # Provider Registry
    "ProviderRegistry",
    "ProviderRegistration",
    "ProviderCapability",
    "ProviderSelection",
    "ProviderSummary",
    "ProviderType",
    # Service Composer
    "compose",
    "compose_service",
    "startup_plan",
    "validate_plan",
    "CompositionPlan",
    "CompositionService",
    "CompositionDependency",
    "CompositionSummary",
    # Runtime Bootstrap
    "bootstrap",
    "bootstrap_service",
    "verify_graph",
    "BootstrappedPlatform",
    "BootstrappedService",
    "BootstrapGraph",
    "BootstrapSummary",
    # Application Host
    "create_host",
    "host_application",
    "change_state",
    "remove_application",
    "canonical_host_id",
    "canonical_hosted_id",
    "can_transition",
    "ApplicationHost",
    "HostedApplication",
    "ApplicationLifecycle",
    "ApplicationState",
    "HostSummary",
    # Application Runtime
    "create_runtime",
    "bind_service",
    "unbind_service",
    "canonical_runtime_id",
    "canonical_runtime_context_id",
    "canonical_binding_id",
    "ApplicationRuntime",
    "RuntimeContext",
    "RuntimeBinding",
    "RuntimeLifecycle",
    "RuntimeLifecycleState",
    "RuntimeSummary",
    # Lifecycle
    "create_platform",
    "create_identity",
    "register_runtime",
    "register_application",
    "register_adapter",
    "register_provider",
    "compose_services",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_platform",
    "validate_platform_identity",
    "validate_platform_configuration",
    "validate_platform_composition",
    "validate_platform_registry",
    "validate_platform_summary",
    "compute_summary",
    # Contracts
    "PlatformRegistry",
    "PlatformRepository",
    "PlatformValidator",
    "PlatformIdentityProvider",
    "create_platform_for_name",
    "get_platform",
    "upsert_platform",
    # Exceptions
    "PlatformError",
    "PlatformValidationError",
    "PlatformIdentityError",
    "PlatformCompositionError",
    "PlatformNotFoundError",
    "DuplicateAdapterError",
    "UnknownAdapterError",
    "InvalidAdapterError",
    "CircularDependencyError",
    "MissingDependencyError",
    "DuplicateProviderError",
    "UnknownProviderError",
    "ProviderResolutionError",
    "CompositionError",
    "CompositionValidationError",
    "UnresolvedCompositionError",
    "BootstrapError",
    "BootstrapValidationError",
    "IncompleteBootstrapError",
    "HostError",
    "HostValidationError",
    "DuplicateHostedApplicationError",
    "UnknownHostedApplicationError",
    "ApplicationRuntimeError",
    "RuntimeBindingError",
    "RuntimeValidationError",
]
