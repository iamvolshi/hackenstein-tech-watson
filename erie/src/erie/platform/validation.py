"""Platform-domain validation.

Runtime invariants only. No infrastructure validation. Validation recomputes
deterministic identity and checks structural invariants: valid runtime/engine
references, unique registrations, valid adapter references, configuration
integrity, composition integrity, config-registry consistency, and summary
consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.platform.identity import (
    canonical_platform_id as _canonical_platform_id,
)
from erie.platform.identity import (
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
)
from erie.platform.models import (
    Platform,
    PlatformComposition,
    PlatformConfiguration,
    PlatformIdentity,
    PlatformRegistry,
    PlatformSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_platform",
    "validate_platform_identity",
    "validate_platform_configuration",
    "validate_platform_composition",
    "validate_platform_registry",
    "validate_platform_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a platform object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def compute_summary(platform: Platform) -> PlatformSummary:
    """Derive the platform summary deterministically."""
    return PlatformSummary(
        platform_id=platform.platform_id,
        application_count=len(platform.registry.applications),
        runtime_count=len(platform.registry.runtimes),
        adapter_count=len(platform.registry.adapters),
        provider_count=len(platform.registry.providers),
    )


def validate_platform_identity(
    identity: PlatformIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`PlatformIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "PlatformIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.platform_id or not identity.platform_id.startswith("platform_"):
        issues.append(
            _issue(
                "invalid_platform_id",
                "platform_id must be a 'platform_' id.",
            )
        )

    if not normalize_platform_name(identity.platform_name):
        issues.append(
            _issue(
                "missing_platform_name",
                "platform_name must be non-empty.",
            )
        )

    if normalize_platform_name(identity.platform_name):
        expected = _canonical_platform_id(
            identity.platform_name, schema_version=identity.schema_version
        )
        if identity.platform_id != expected:
            issues.append(
                _issue(
                    "platform_id_mismatch",
                    f"platform_id {identity.platform_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_platform_configuration(
    configuration: PlatformConfiguration | None,
) -> ValidationResult:
    """Validate a :class:`PlatformConfiguration`: refs and uniqueness."""
    if configuration is None:
        return ValidationResult.fail(
            _issue(
                "missing_configuration",
                "PlatformConfiguration must not be null.",
            )
        )

    issues: list[ValidationIssue] = []

    for name, check in (
        ("enabled_runtimes", is_runtime_id),
        ("enabled_adapters", is_adapter_id),
        ("registered_applications", is_application_id),
        ("available_providers", is_provider_id),
    ):
        values = getattr(configuration, name)
        seen: set[str] = set()
        for i, value in enumerate(values):
            if not check(value):
                issues.append(
                    _issue(
                        "invalid_configuration_reference",
                        f"{name}[{i}] has an invalid reference {value!r}.",
                    )
                )
            if value in seen:
                issues.append(
                    _issue(
                        "duplicate_configuration_reference",
                        f"{name} contains duplicate {value!r}.",
                    )
                )
            seen.add(value)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_platform_composition(
    composition: PlatformComposition | None,
) -> ValidationResult:
    """Validate a :class:`PlatformComposition`: valid references."""
    if composition is None:
        return ValidationResult.fail(
            _issue("missing_composition", "PlatformComposition must not be null.")
        )

    issues: list[ValidationIssue] = []

    if composition.runtime_id is not None and not is_runtime_id(
        composition.runtime_id
    ):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if composition.messaging_id is not None and not is_messaging_id(
        composition.messaging_id
    ):
        issues.append(
            _issue(
                "invalid_messaging",
                "messaging_id must be a 'message_' id.",
            )
        )

    if composition.delegation_id is not None and not is_delegation_id(
        composition.delegation_id
    ):
        issues.append(
            _issue(
                "invalid_delegation",
                "delegation_id must be a 'delegation_' id.",
            )
        )

    if composition.orchestration_id is not None and not is_orchestration_id(
        composition.orchestration_id
    ):
        issues.append(
            _issue(
                "invalid_orchestration",
                "orchestration_id must be an 'orchestration_' id.",
            )
        )

    if composition.persistence_id is not None and not is_persistence_id(
        composition.persistence_id
    ):
        issues.append(
            _issue(
                "invalid_persistence",
                "persistence_id must be a 'persistence_' id.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_platform_registry(
    registry: PlatformRegistry | None,
) -> ValidationResult:
    """Validate a :class:`PlatformRegistry`: refs and uniqueness."""
    if registry is None:
        return ValidationResult.fail(
            _issue("missing_registry", "PlatformRegistry must not be null.")
        )

    issues: list[ValidationIssue] = []

    for name, check in (
        ("applications", is_application_id),
        ("adapters", is_adapter_id),
        ("providers", is_provider_id),
        ("runtimes", is_runtime_id),
    ):
        values = getattr(registry, name)
        seen: set[str] = set()
        for i, value in enumerate(values):
            if not check(value):
                issues.append(
                    _issue(
                        "invalid_registration",
                        f"{name}[{i}] has an invalid reference {value!r}.",
                    )
                )
            if value in seen:
                issues.append(
                    _issue(
                        "duplicate_registration",
                        f"{name} contains duplicate {value!r}.",
                    )
                )
            seen.add(value)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_platform_summary(
    summary: PlatformSummary | None,
) -> ValidationResult:
    """Validate a :class:`PlatformSummary`: derived counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    for name in ("application_count", "runtime_count", "adapter_count", "provider_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue(
                    "negative_count",
                    f"PlatformSummary.{name} must be non-negative.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(
    stored: PlatformSummary, computed: PlatformSummary
) -> bool:
    return (
        stored.platform_id == computed.platform_id
        and stored.application_count == computed.application_count
        and stored.runtime_count == computed.runtime_count
        and stored.adapter_count == computed.adapter_count
        and stored.provider_count == computed.provider_count
    )


def validate_platform(
    platform: Platform | None,
) -> ValidationResult:
    """Validate a :class:`Platform`: identity, references, configuration,
    composition, registry, and summary."""
    if platform is None:
        return ValidationResult.fail(
            _issue("missing_platform", "Platform must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not platform.platform_id or not platform.platform_id.startswith("platform_"):
        issues.append(
            _issue(
                "invalid_platform_id",
                "platform_id must be a 'platform_' id.",
            )
        )

    if not normalize_platform_name(platform.platform_name):
        issues.append(
            _issue(
                "missing_platform_name",
                "platform_name must be non-empty.",
            )
        )

    if platform.engine_id is not None and not is_engine_id(platform.engine_id):
        issues.append(
            _issue(
                "invalid_engine",
                "engine_id must be an 'engine_' id.",
            )
        )

    if normalize_platform_name(platform.platform_name):
        expected = _canonical_platform_id(
            platform.platform_name, schema_version=platform.schema_version
        )
        if platform.platform_id != expected:
            issues.append(
                _issue(
                    "platform_id_mismatch",
                    f"platform_id {platform.platform_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    config_result = validate_platform_configuration(platform.config)
    for issue in config_result.issues:
        issues.append(issue)

    composition_result = validate_platform_composition(platform.composition)
    for issue in composition_result.issues:
        issues.append(issue)

    registry_result = validate_platform_registry(platform.registry)
    for issue in registry_result.issues:
        issues.append(issue)

    # Config-registry consistency: enabled/available/registered must be
    # registered in the registry.
    registered_runtimes = set(platform.registry.runtimes)
    for value in platform.config.enabled_runtimes:
        if value not in registered_runtimes:
            issues.append(
                _issue(
                    "enabled_runtime_unregistered",
                    f"Enabled runtime {value!r} is not registered.",
                )
            )

    registered_adapters = set(platform.registry.adapters)
    for value in platform.config.enabled_adapters:
        if value not in registered_adapters:
            issues.append(
                _issue(
                    "enabled_adapter_unregistered",
                    f"Enabled adapter {value!r} is not registered.",
                )
            )

    registered_applications = set(platform.registry.applications)
    for value in platform.config.registered_applications:
        if value not in registered_applications:
            issues.append(
                _issue(
                    "registered_application_unregistered",
                    f"Configured application {value!r} is not registered.",
                )
            )

    registered_providers = set(platform.registry.providers)
    for value in platform.config.available_providers:
        if value not in registered_providers:
            issues.append(
                _issue(
                    "available_provider_unregistered",
                    f"Available provider {value!r} is not registered.",
                )
            )

    # Summary consistency.
    computed_summary = compute_summary(platform)
    if not _summary_fields_match(platform.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Platform.summary must match the derived summary.",
            )
        )
    summary_result = validate_platform_summary(platform.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
