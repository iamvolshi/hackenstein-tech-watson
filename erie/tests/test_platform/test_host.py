"""Tests for the Application Host — the sixth executable Platform service."""

from __future__ import annotations

import pytest

from erie.platform.exceptions import (
    DuplicateHostedApplicationError,
    HostError,
    HostValidationError,
    PlatformError,
    UnknownHostedApplicationError,
)
from erie.platform.host import (
    ApplicationHost,
    ApplicationLifecycle,
    ApplicationState,
    HostedApplication,
    HostSummary,
    allowed_transitions,
    can_transition,
    canonical_host_id,
    canonical_hosted_id,
    change_state,
    create_host,
    derive_summary,
    host_application,
    remove_application,
    validate,
)
from erie.platform.validation import ValidationResult


def hosted_id(application_id: str, host: ApplicationHost) -> str:
    return canonical_hosted_id(application_id, host.host_id)


def registered_host() -> ApplicationHost:
    return create_host("platform_test")


class TestCreateHost:
    def test_create_host(self) -> None:
        host = create_host("platform_test")
        assert isinstance(host, ApplicationHost)
        assert host.platform_id == "platform_test"
        assert host.applications == ()
        assert host.summary == HostSummary(0, 0, 0, 0, 0, 0)

    def test_deterministic_host_id(self) -> None:
        a = create_host("platform_test")
        b = create_host("platform_test")
        assert a.host_id == b.host_id
        assert a.host_id.startswith("host_")
        assert a.host_id == canonical_host_id("platform_test")

    def test_host_id_differs_by_platform(self) -> None:
        assert create_host("platform_a").host_id != create_host("platform_b").host_id

    def test_empty_platform_raises(self) -> None:
        with pytest.raises(HostValidationError, match="platform_id"):
            create_host("")

    def test_empty_platform_is_host_error(self) -> None:
        with pytest.raises(HostError):
            create_host("   ")


class TestHostApplication:
    def test_hosts_registered(self) -> None:
        host = host_application(registered_host(), "application_sherlock")
        assert len(host.applications) == 1
        app = host.applications[0]
        assert isinstance(app, HostedApplication)
        assert app.application_id == "application_sherlock"
        assert app.application_name == "application_sherlock"
        assert app.state == ApplicationState.REGISTERED
        assert app.platform_id == "platform_test"
        assert app.lifecycle.state == ApplicationState.REGISTERED

    def test_deterministic_hosted_id(self) -> None:
        a = host_application(registered_host(), "application_sherlock")
        b = host_application(registered_host(), "application_sherlock")
        assert a.applications[0].hosted_application_id == b.applications[0].hosted_application_id
        assert a.applications[0].hosted_application_id == canonical_hosted_id(
            "application_sherlock", a.host_id
        )
        assert a.applications[0].hosted_application_id.startswith("hosted_")

    def test_hosted_id_differs_by_host(self) -> None:
        host_a = create_host("platform_a")
        host_b = create_host("platform_b")
        assert canonical_hosted_id("application_x", host_a.host_id) != canonical_hosted_id(
            "application_x", host_b.host_id
        )

    def test_application_name_and_profile_ids(self) -> None:
        host = host_application(
            registered_host(),
            "application_x",
            application_name="Sherlock",
            profile_ids=("profile_1", "profile_2"),
            metadata={"region": "us"},
        )
        app = host.applications[0]
        assert app.application_name == "Sherlock"
        assert app.profile_ids == ("profile_1", "profile_2")
        assert app.metadata == {"region": "us"}

    def test_duplicate_raises(self) -> None:
        host = host_application(registered_host(), "application_x")
        with pytest.raises(DuplicateHostedApplicationError, match="already hosted"):
            host_application(host, "application_x")

    def test_duplicate_is_host_error(self) -> None:
        host = host_application(registered_host(), "application_x")
        with pytest.raises(HostError):
            host_application(host, "application_x")

    def test_empty_application_id_raises(self) -> None:
        with pytest.raises(HostValidationError, match="application_id"):
            host_application(registered_host(), "  ")

    def test_original_host_unchanged(self) -> None:
        original = registered_host()
        updated = host_application(original, "application_x")
        assert original.applications == ()
        assert len(updated.applications) == 1


class TestLifecycleTransitions:
    def test_transition_table(self) -> None:
        assert can_transition(ApplicationState.REGISTERED, ApplicationState.LOADED)
        assert can_transition(ApplicationState.REGISTERED, ApplicationState.STOPPED)
        assert can_transition(ApplicationState.LOADED, ApplicationState.ACTIVE)
        assert can_transition(ApplicationState.LOADED, ApplicationState.STOPPED)
        assert can_transition(ApplicationState.ACTIVE, ApplicationState.SUSPENDED)
        assert can_transition(ApplicationState.ACTIVE, ApplicationState.STOPPED)
        assert can_transition(ApplicationState.SUSPENDED, ApplicationState.ACTIVE)

    def test_forbidden_transitions(self) -> None:
        assert not can_transition(ApplicationState.REGISTERED, ApplicationState.ACTIVE)
        assert not can_transition(ApplicationState.LOADED, ApplicationState.SUSPENDED)
        assert not can_transition(ApplicationState.SUSPENDED, ApplicationState.STOPPED)
        assert not can_transition(ApplicationState.STOPPED, ApplicationState.ACTIVE)
        assert not can_transition(ApplicationState.STOPPED, ApplicationState.LOADED)

    def test_stopped_is_terminal(self) -> None:
        lifecycle = ApplicationLifecycle.for_state(ApplicationState.STOPPED)
        assert lifecycle.is_terminal
        assert lifecycle.allowed_transitions == ()
        assert not ApplicationLifecycle.for_state(
            ApplicationState.ACTIVE
        ).is_terminal

    def test_lifecycle_allowed_transitions(self) -> None:
        loaded = ApplicationLifecycle.for_state(ApplicationState.LOADED)
        assert loaded.state == ApplicationState.LOADED
        assert set(loaded.allowed_transitions) == {
            ApplicationState.ACTIVE,
            ApplicationState.STOPPED,
        }
        assert loaded.can_transition(ApplicationState.ACTIVE)
        assert not loaded.can_transition(ApplicationState.SUSPENDED)

    def test_change_state_sequence(self) -> None:
        host = host_application(registered_host(), "application_x")
        hosted_id = host.applications[0].hosted_application_id
        host = change_state(host, hosted_id, ApplicationState.LOADED)
        assert host.applications[0].state == ApplicationState.LOADED
        assert host.applications[0].lifecycle.state == ApplicationState.LOADED
        host = change_state(host, hosted_id, ApplicationState.ACTIVE)
        host = change_state(host, hosted_id, ApplicationState.SUSPENDED)
        host = change_state(host, hosted_id, ApplicationState.ACTIVE)
        host = change_state(host, hosted_id, ApplicationState.STOPPED)
        assert host.applications[0].state == ApplicationState.STOPPED
        assert host.applications[0].lifecycle.is_terminal

    def test_invalid_transition_raises(self) -> None:
        host = host_application(registered_host(), "application_x")
        hosted_id = host.applications[0].hosted_application_id
        with pytest.raises(HostValidationError, match="cannot transition"):
            change_state(host, hosted_id, ApplicationState.ACTIVE)

    def test_terminal_never_regressed(self) -> None:
        host = host_application(registered_host(), "application_x")
        hosted_id = host.applications[0].hosted_application_id
        host = change_state(host, hosted_id, ApplicationState.STOPPED)
        with pytest.raises(HostValidationError):
            change_state(host, hosted_id, ApplicationState.ACTIVE)

    def test_unknown_hosted_raises(self) -> None:
        host = host_application(registered_host(), "application_x")
        with pytest.raises(UnknownHostedApplicationError, match="not hosted"):
            change_state(host, "hosted_unknown", ApplicationState.LOADED)

    def test_unknown_hosted_is_platform_error(self) -> None:
        host = host_application(registered_host(), "application_x")
        with pytest.raises(PlatformError):
            change_state(host, "hosted_unknown", ApplicationState.LOADED)


class TestRemoveApplication:
    def test_remove(self) -> None:
        host = host_application(registered_host(), "application_x")
        hosted_id = host.applications[0].hosted_application_id
        updated = remove_application(host, hosted_id)
        assert updated.applications == ()
        assert updated.summary.application_count == 0

    def test_remove_unknown_raises(self) -> None:
        host = host_application(registered_host(), "application_x")
        with pytest.raises(UnknownHostedApplicationError):
            remove_application(host, "hosted_unknown")

    def test_remove_one_of_many(self) -> None:
        host = host_application(registered_host(), "application_a")
        host = host_application(host, "application_b")
        hosted_a = canonical_hosted_id("application_a", host.host_id)
        updated = remove_application(host, hosted_a)
        assert [a.application_id for a in updated.applications] == ["application_b"]


class TestSummary:
    def test_summary_counts(self) -> None:
        host = host_application(registered_host(), "application_a")
        host = host_application(host, "application_b")
        host = host_application(host, "application_c")
        id_a = canonical_hosted_id("application_a", host.host_id)
        id_b = canonical_hosted_id("application_b", host.host_id)
        host = change_state(host, id_a, ApplicationState.LOADED)
        host = change_state(host, id_a, ApplicationState.ACTIVE)
        host = change_state(host, id_b, ApplicationState.STOPPED)
        summary = host.summary
        assert isinstance(summary, HostSummary)
        assert summary.application_count == 3
        assert summary.registered_count == 1
        assert summary.loaded_count == 0
        assert summary.active_count == 1
        assert summary.suspended_count == 0
        assert summary.stopped_count == 1

    def test_derive_summary_matches(self) -> None:
        host = host_application(registered_host(), "application_a")
        assert derive_summary(host) == host.summary
        assert derive_summary(registered_host()) == HostSummary(0, 0, 0, 0, 0, 0)


class TestValidation:
    def test_valid_host(self) -> None:
        host = host_application(registered_host(), "application_x")
        result = validate(host)
        assert result.valid
        assert result.issues == ()

    def test_none_host(self) -> None:
        result = validate(None)
        assert isinstance(result, ValidationResult)
        assert not result.valid
        assert result.issues[0].code == "missing_host"

    def test_host_id_mismatch(self) -> None:
        host = ApplicationHost(
            host_id="host_wrong",
            platform_id="platform_test",
            applications=(),
            summary=HostSummary(0, 0, 0, 0, 0, 0),
        )
        result = validate(host)
        codes = {issue.code for issue in result.issues}
        assert "host_id_mismatch" in codes

    def test_invalid_platform_reference(self) -> None:
        host = ApplicationHost(
            host_id=canonical_host_id("not_a_platform"),
            platform_id="not_a_platform",
            applications=(),
            summary=HostSummary(0, 0, 0, 0, 0, 0),
        )
        result = validate(host)
        codes = {issue.code for issue in result.issues}
        assert "invalid_platform_reference" in codes

    def test_duplicate_application(self) -> None:
        host = host_application(registered_host(), "application_a")
        hosted = host.applications[0]
        duplicate = ApplicationHost(
            host_id=host.host_id,
            platform_id=host.platform_id,
            applications=(hosted, hosted),
            summary=HostSummary(2, 2, 0, 0, 0, 0),
        )
        result = validate(duplicate)
        codes = {issue.code for issue in result.issues}
        assert "duplicate_hosted_application" in codes
        assert "duplicate_application" in codes

    def test_lifecycle_inconsistent(self) -> None:
        host = host_application(registered_host(), "application_a")
        hosted = host.applications[0]
        broken = ApplicationHost(
            host_id=host.host_id,
            platform_id=host.platform_id,
            applications=(
                HostedApplication(
                    hosted_application_id=hosted.hosted_application_id,
                    application_id=hosted.application_id,
                    application_name=hosted.application_name,
                    platform_id=hosted.platform_id,
                    state=ApplicationState.ACTIVE,
                    lifecycle=ApplicationLifecycle.for_state(
                        ApplicationState.REGISTERED
                    ),
                ),
            ),
            summary=HostSummary(1, 0, 0, 1, 0, 0),
        )
        result = validate(broken)
        codes = {issue.code for issue in result.issues}
        assert "lifecycle_inconsistent" in codes

    def test_summary_inconsistent(self) -> None:
        host = host_application(registered_host(), "application_a")
        broken = ApplicationHost(
            host_id=host.host_id,
            platform_id=host.platform_id,
            applications=host.applications,
            summary=HostSummary(0, 0, 0, 0, 0, 0),
        )
        result = validate(broken)
        codes = {issue.code for issue in result.issues}
        assert "summary_inconsistent" in codes

    def test_hosted_id_mismatch(self) -> None:
        host = host_application(registered_host(), "application_a")
        hosted = host.applications[0]
        broken = ApplicationHost(
            host_id=host.host_id,
            platform_id=host.platform_id,
            applications=(
                HostedApplication(
                    hosted_application_id="hosted_wrong",
                    application_id=hosted.application_id,
                    application_name=hosted.application_name,
                    platform_id=hosted.platform_id,
                    state=ApplicationState.REGISTERED,
                ),
            ),
            summary=HostSummary(1, 1, 0, 0, 0, 0),
        )
        result = validate(broken)
        codes = {issue.code for issue in result.issues}
        assert "hosted_application_id_mismatch" in codes


class TestEdgeCases:
    def test_host_multiple_applications(self) -> None:
        host = host_application(registered_host(), "application_a")
        host = host_application(host, "application_b")
        assert host.summary.application_count == 2

    def test_remove_then_rehost(self) -> None:
        host = host_application(registered_host(), "application_a")
        hosted_id = canonical_hosted_id("application_a", host.host_id)
        host = remove_application(host, hosted_id)
        host = host_application(host, "application_a")
        assert host.summary.application_count == 1

    def test_models_are_immutable(self) -> None:
        host = host_application(registered_host(), "application_a")
        with pytest.raises(AttributeError):
            host.applications = ()  # type: ignore[misc]
        with pytest.raises(AttributeError):
            host.applications[0].state = ApplicationState.ACTIVE  # type: ignore[misc]

    def test_allowed_transitions_sorted(self) -> None:
        states = allowed_transitions(ApplicationState.ACTIVE)
        assert states == (ApplicationState.STOPPED, ApplicationState.SUSPENDED)
