"""ERIE Application Host.

The Application Host is the sixth executable Platform service. It consumes a
bootstrapped Platform and hosts one or more ERIE applications as immutable
registrations with a deterministic lifecycle.

The host answers one question: which ERIE applications are hosted by this
Platform, and what is their deterministic lifecycle? It models application
composition and never executes applications, never serves HTTP, never creates
UI, and never starts processes.

The host models application hosting only. All operations are pure and
immutable: every operation returns a new :class:`ApplicationHost`.

Lifecycle model:

  - States: ``registered``, ``loaded``, ``active``, ``suspended``, ``stopped``.
  - Allowed transitions: ``registered -> loaded|stopped``,
    ``loaded -> active|stopped``, ``active -> suspended|stopped``,
    ``suspended -> active``. ``stopped`` is terminal and never regressed.

Identity strategy:

  - ``host_id = "host_" + sha256(platform_id + "|" + schema_version)[:16]``
  - ``hosted_application_id = "hosted_" + sha256(application_id + "|" + host_id)[:16]``
  - No UUIDs, no timestamps, no randomness.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.platform.exceptions import (
    DuplicateHostedApplicationError,
    HostValidationError,
    UnknownHostedApplicationError,
)
from erie.platform.identity import (
    SCHEMA_VERSION,
    SEPARATOR,
    is_platform_id,
)
from erie.platform.validation import ValidationIssue, ValidationResult
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "ApplicationHost",
    "ApplicationLifecycle",
    "ApplicationState",
    "HostSummary",
    "HostedApplication",
    "can_transition",
    "canonical_host_id",
    "canonical_hosted_id",
    "change_state",
    "create_host",
    "host_application",
    "remove_application",
]

HOST_PREFIX = "host_"
HOSTED_PREFIX = "hosted_"


class ApplicationState(StrEnum):
    """Semantic lifecycle states for a hosted ERIE application."""

    REGISTERED = "registered"
    LOADED = "loaded"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    STOPPED = "stopped"


_TRANSITIONS: dict[ApplicationState, frozenset[ApplicationState]] = {
    ApplicationState.REGISTERED: frozenset(
        {ApplicationState.LOADED, ApplicationState.STOPPED}
    ),
    ApplicationState.LOADED: frozenset(
        {ApplicationState.ACTIVE, ApplicationState.STOPPED}
    ),
    ApplicationState.ACTIVE: frozenset(
        {ApplicationState.SUSPENDED, ApplicationState.STOPPED}
    ),
    ApplicationState.SUSPENDED: frozenset({ApplicationState.ACTIVE}),
    ApplicationState.STOPPED: frozenset(),
}


def allowed_transitions(state: ApplicationState) -> tuple[ApplicationState, ...]:
    """Return the states reachable from ``state``, sorted deterministically."""
    return tuple(sorted(_TRANSITIONS[state], key=lambda s: s.value))


def can_transition(source: ApplicationState, target: ApplicationState) -> bool:
    """Return whether ``source -> target`` is an allowed transition."""
    return target in _TRANSITIONS[source]


def is_terminal(state: ApplicationState) -> bool:
    """Return whether ``state`` is terminal (never regressed)."""
    return state == ApplicationState.STOPPED


@dataclass(frozen=True)
class ApplicationLifecycle:
    """The deterministic lifecycle of one hosted application."""

    state: ApplicationState
    allowed_transitions: tuple[ApplicationState, ...] = field(default_factory=tuple)

    @classmethod
    def for_state(cls, state: ApplicationState) -> ApplicationLifecycle:
        return cls(state=state, allowed_transitions=allowed_transitions(state))

    def can_transition(self, target: ApplicationState) -> bool:
        return target in self.allowed_transitions

    @property
    def is_terminal(self) -> bool:
        return is_terminal(self.state)


@dataclass(frozen=True)
class HostedApplication:
    """One hosted ERIE application: references only, no running process."""

    hosted_application_id: str
    application_id: str
    application_name: str
    platform_id: str
    state: ApplicationState
    profile_ids: tuple[str, ...] = ()
    lifecycle: ApplicationLifecycle = field(
        default_factory=lambda: ApplicationLifecycle.for_state(
            ApplicationState.REGISTERED
        )
    )
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HostSummary:
    """Derived, deterministic counts for an application host."""

    application_count: int
    registered_count: int
    loaded_count: int
    active_count: int
    suspended_count: int
    stopped_count: int


@dataclass(frozen=True)
class ApplicationHost:
    """One immutable application host over a bootstrapped Platform."""

    host_id: str
    platform_id: str
    applications: tuple[HostedApplication, ...] = field(default_factory=tuple)
    summary: HostSummary = field(
        default_factory=lambda: HostSummary(0, 0, 0, 0, 0, 0)
    )


def canonical_host_id(platform_id: str) -> str:
    """Deterministic host id from a platform id + schema version."""
    payload = f"{platform_id}{SEPARATOR}{SCHEMA_VERSION}"
    return f"{HOST_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_hosted_id(application_id: str, host_id: str) -> str:
    """Deterministic hosted application id from application id + host id."""
    payload = f"{application_id}{SEPARATOR}{host_id}"
    return f"{HOSTED_PREFIX}{_truncate(_sha256_hex(payload))}"


def _summary(applications: tuple[HostedApplication, ...]) -> HostSummary:
    counts = {state: 0 for state in ApplicationState}
    for application in applications:
        counts[application.state] += 1
    return HostSummary(
        application_count=len(applications),
        registered_count=counts[ApplicationState.REGISTERED],
        loaded_count=counts[ApplicationState.LOADED],
        active_count=counts[ApplicationState.ACTIVE],
        suspended_count=counts[ApplicationState.SUSPENDED],
        stopped_count=counts[ApplicationState.STOPPED],
    )


def _rebuild(
    host: ApplicationHost, applications: tuple[HostedApplication, ...]
) -> ApplicationHost:
    return ApplicationHost(
        host_id=host.host_id,
        platform_id=host.platform_id,
        applications=applications,
        summary=_summary(applications),
    )


def _find(host: ApplicationHost, hosted_application_id: str) -> HostedApplication:
    for application in host.applications:
        if application.hosted_application_id == hosted_application_id:
            return application
    raise UnknownHostedApplicationError(
        f"hosted application {hosted_application_id!r} is not hosted."
    )


def create_host(platform_id: str) -> ApplicationHost:
    """Create an empty host for a bootstrapped Platform id.

    Raises :class:`HostValidationError` when the platform id is empty.
    """
    normalized = str(platform_id).strip() if platform_id else ""
    if not normalized:
        raise HostValidationError("platform_id is required.")
    return ApplicationHost(
        host_id=canonical_host_id(normalized),
        platform_id=normalized,
        applications=(),
        summary=_summary(()),
    )


def host_application(
    host: ApplicationHost,
    application_id: str,
    application_name: str | None = None,
    profile_ids: tuple[str, ...] = (),
    metadata: dict[str, Any] | None = None,
) -> ApplicationHost:
    """Host an application on ``host``, returning a new host.

    The application starts in the ``registered`` state. Raises
    :class:`DuplicateHostedApplicationError` when the application is already
    hosted.
    """
    normalized_id = str(application_id).strip() if application_id else ""
    if not normalized_id:
        raise HostValidationError("application_id is required.")
    existing = {application.application_id for application in host.applications}
    if normalized_id in existing:
        raise DuplicateHostedApplicationError(
            f"application {normalized_id!r} is already hosted."
        )
    name = (
        str(application_name).strip()
        if application_name is not None
        else normalized_id
    )
    if not name:
        raise HostValidationError("application_name is required.")
    hosted = HostedApplication(
        hosted_application_id=canonical_hosted_id(normalized_id, host.host_id),
        application_id=normalized_id,
        application_name=name,
        platform_id=host.platform_id,
        state=ApplicationState.REGISTERED,
        profile_ids=tuple(profile_ids),
        lifecycle=ApplicationLifecycle.for_state(ApplicationState.REGISTERED),
        metadata=deepcopy(metadata or {}),
    )
    return _rebuild(host, host.applications + (hosted,))


def change_state(
    host: ApplicationHost, hosted_application_id: str, new_state: ApplicationState
) -> ApplicationHost:
    """Transition a hosted application, returning a new host.

    Raises :class:`UnknownHostedApplicationError` for unknown ids and
    :class:`HostValidationError` for disallowed transitions.
    """
    hosted = _find(host, hosted_application_id)
    if not can_transition(hosted.state, new_state):
        raise HostValidationError(
            f"cannot transition {hosted.application_id!r} from "
            f"{hosted.state.value} to {new_state.value}."
        )
    updated = HostedApplication(
        hosted_application_id=hosted.hosted_application_id,
        application_id=hosted.application_id,
        application_name=hosted.application_name,
        platform_id=hosted.platform_id,
        state=new_state,
        profile_ids=hosted.profile_ids,
        lifecycle=ApplicationLifecycle.for_state(new_state),
        metadata=deepcopy(hosted.metadata),
    )
    applications = tuple(
        updated
        if application.hosted_application_id == hosted_application_id
        else application
        for application in host.applications
    )
    return _rebuild(host, applications)


def remove_application(
    host: ApplicationHost, hosted_application_id: str
) -> ApplicationHost:
    """Remove a hosted application, returning a new host."""
    _find(host, hosted_application_id)
    applications = tuple(
        application
        for application in host.applications
        if application.hosted_application_id != hosted_application_id
    )
    return _rebuild(host, applications)


def derive_summary(host: ApplicationHost) -> HostSummary:
    """Derive the host summary from the current applications."""
    return _summary(host.applications)


def validate(host: ApplicationHost | None) -> ValidationResult:
    """Validate a host without raising.

    Checks deterministic identity, unique hosted applications, lifecycle
    consistency, platform reference integrity, and summary consistency.
    """
    if host is None:
        return ValidationResult.fail(
            ValidationIssue("missing_host", "ApplicationHost must not be null.")
        )

    issues: list[ValidationIssue] = []

    expected_host_id = canonical_host_id(host.platform_id)
    if host.host_id != expected_host_id:
        issues.append(
            ValidationIssue(
                "host_id_mismatch",
                f"host_id {host.host_id!r} does not match deterministic id "
                f"{expected_host_id!r}.",
            )
        )

    if not host.platform_id or not is_platform_id(host.platform_id):
        issues.append(
            ValidationIssue(
                "invalid_platform_reference",
                "platform_id must be a 'platform_' id.",
            )
        )

    hosted_ids: set[str] = set()
    application_ids: set[str] = set()
    for application in host.applications:
        expected = canonical_hosted_id(application.application_id, host.host_id)
        if application.hosted_application_id != expected:
            issues.append(
                ValidationIssue(
                    "hosted_application_id_mismatch",
                    f"hosted application {application.application_id!r} has an "
                    f"incorrect hosted_application_id.",
                )
            )
        if application.hosted_application_id in hosted_ids:
            issues.append(
                ValidationIssue(
                    "duplicate_hosted_application",
                    f"duplicate hosted application "
                    f"{application.hosted_application_id!r}.",
                )
            )
        hosted_ids.add(application.hosted_application_id)
        if application.application_id in application_ids:
            issues.append(
                ValidationIssue(
                    "duplicate_application",
                    f"application {application.application_id!r} is hosted "
                    "more than once.",
                )
            )
        application_ids.add(application.application_id)
        if not application.application_name:
            issues.append(
                ValidationIssue(
                    "missing_application_name",
                    f"application {application.application_id!r} has no name.",
                )
            )
        if application.platform_id != host.platform_id:
            issues.append(
                ValidationIssue(
                    "platform_reference_mismatch",
                    f"application {application.application_id!r} references a "
                    "different platform.",
                )
            )
        if application.lifecycle.state != application.state:
            issues.append(
                ValidationIssue(
                    "lifecycle_inconsistent",
                    f"application {application.application_id!r} lifecycle "
                    "state does not match its state.",
                )
            )
        if application.lifecycle.allowed_transitions != allowed_transitions(
            application.state
        ):
            issues.append(
                ValidationIssue(
                    "lifecycle_inconsistent",
                    f"application {application.application_id!r} lifecycle "
                    "transitions are inconsistent.",
                )
            )

    derived = derive_summary(host)
    if host.summary != derived:
        issues.append(
            ValidationIssue(
                "summary_inconsistent",
                "ApplicationHost.summary must match the derived summary.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
