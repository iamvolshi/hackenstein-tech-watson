from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import peep
from peep.command import (
    COMMAND_STATE_COMPLETED,
    COMMAND_STATE_CREATED,
    COMMAND_STATE_FAILED,
    COMMAND_STATE_RUNNING,
    PeepCommand,
    validate_command,
)


def make_command(**overrides: object) -> PeepCommand:
    base: dict[str, object] = {
        "command_id": "cmd-1",
        "session_id": "session-1",
        "command_text": "Get-Date",
        "created_at": datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        "state": COMMAND_STATE_CREATED,
    }
    base.update(overrides)
    return PeepCommand(**base)  # type: ignore[arg-type]


def test_valid_command_passes_validation() -> None:
    validate_command(make_command())


def test_empty_command_id_raises() -> None:
    command = make_command(command_id="")
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "command_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_session_id_raises() -> None:
    command = make_command(session_id="")
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "session_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_command_text_raises() -> None:
    command = make_command(command_text="")
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "command_text must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_state_raises() -> None:
    command = make_command(state="")
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "state must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_state_raises() -> None:
    command = make_command(state="paused")
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "invalid command state"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_schema_version_raises() -> None:
    command = make_command(schema_version=2)
    try:
        validate_command(command)
    except ValueError as exc:
        assert str(exc) == "schema_version must equal 1"
    else:
        raise AssertionError("expected ValueError")


def test_metadata_default_is_empty_dict() -> None:
    command = make_command()
    assert command.metadata == {}


def test_metadata_default_per_instance() -> None:
    a = make_command()
    b = make_command()
    assert a.metadata is not b.metadata


def test_frozen_command_rejects_assignment() -> None:
    command = make_command()
    try:
        command.command_id = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_command_state_constants() -> None:
    assert COMMAND_STATE_CREATED == "created"
    assert COMMAND_STATE_RUNNING == "running"
    assert COMMAND_STATE_COMPLETED == "completed"
    assert COMMAND_STATE_FAILED == "failed"


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.PeepCommand is PeepCommand
    assert peep.validate_command is validate_command
    assert peep.COMMAND_STATE_CREATED is COMMAND_STATE_CREATED
    assert peep.COMMAND_STATE_RUNNING is COMMAND_STATE_RUNNING
    assert peep.COMMAND_STATE_COMPLETED is COMMAND_STATE_COMPLETED
    assert peep.COMMAND_STATE_FAILED is COMMAND_STATE_FAILED


def test_state_event_collision_prevented() -> None:
    assert peep.COMMAND_STATE_COMPLETED == "completed"
    assert peep.COMMAND_COMPLETED == "command.completed"
    assert peep.COMMAND_STATE_COMPLETED != peep.COMMAND_COMPLETED
