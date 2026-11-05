"""Platform-domain exception hierarchy.

Every exception chains to :class:`PlatformError` so callers can catch the
whole domain with one ``except PlatformError``.
"""

from __future__ import annotations


class PlatformError(Exception):
    """Base exception for all platform-domain errors."""


class PlatformValidationError(PlatformError):
    """Raised when a platform object violated a runtime invariant."""


class PlatformIdentityError(PlatformError):
    """Raised when a deterministic platform identity cannot be computed."""


class PlatformCompositionError(PlatformError):
    """Raised when composition of platform components fails."""


class PlatformNotFoundError(PlatformError):
    """Raised when a platform object is not found."""


class DuplicateAdapterError(PlatformError):
    """Raised when an adapter with the same adapter_id is already registered."""


class UnknownAdapterError(PlatformError):
    """Raised when an adapter_id cannot be resolved in the Adapter Registry."""


class InvalidAdapterError(PlatformError):
    """Raised when an adapter registration violates validation rules."""


class CircularDependencyError(PlatformError):
    """Raised when adapter dependencies form a cycle during resolution."""


class MissingDependencyError(PlatformError):
    """Raised when a required dependency cannot be resolved."""


class DuplicateProviderError(PlatformError):
    """Raised when a provider with the same provider_id is already registered."""


class UnknownProviderError(PlatformError):
    """Raised when a provider_id cannot be resolved in the Provider Registry."""


class ProviderResolutionError(PlatformError):
    """Raised when no registered provider satisfies a requested capability."""


class CompositionError(PlatformError):
    """Base exception for service composition errors."""


class CompositionValidationError(CompositionError):
    """Raised when a composition plan violates structural invariants."""


class UnresolvedCompositionError(CompositionError):
    """Raised when an adapter or provider cannot be resolved into a service."""


class BootstrapError(PlatformError):
    """Base exception for runtime bootstrap errors."""


class BootstrapValidationError(BootstrapError):
    """Raised when a bootstrap operation receives an invalid input."""


class IncompleteBootstrapError(BootstrapError):
    """Raised when a plan cannot be constructed into a complete graph."""


class HostError(PlatformError):
    """Base exception for application host errors."""


class HostValidationError(HostError):
    """Raised when a host operation violates lifecycle or identity rules."""


class DuplicateHostedApplicationError(HostError):
    """Raised when an application_id is already hosted."""


class UnknownHostedApplicationError(HostError):
    """Raised when a hosted application id cannot be resolved in the host."""


class ApplicationRuntimeError(PlatformError):
    """Base exception for application runtime errors."""


class RuntimeBindingError(ApplicationRuntimeError):
    """Raised when a runtime service binding is invalid or unknown."""


class RuntimeValidationError(ApplicationRuntimeError):
    """Raised when a runtime operation violates lifecycle or identity rules."""
