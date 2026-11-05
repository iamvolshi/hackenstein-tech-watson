from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import peep
from peep.events import (
    COMMAND_COMPLETED,
    COMMAND_OBSERVED,
    EXECUTION_ERROR,
    EXECUTION_INTERRUPTED,
    EXECUTION_WARNING,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PEEP_ADAPTER_FAILED,
    PEEP_EVENT_DROPPED,
    PEEP_OUTPUT_TRUNCATED,
    PROCESS_EXITED,
    PROCESS_STARTED,
    SESSION_ENDED,
    SESSION_STARTED,
    PeepEvent,
    validate_event,
)


def make_event(**overrides: object) -> PeepEvent:
    base: dict[str, object] = {
        "event_id": "evt-1",
        "event_type": SESSION_STARTED,
        "occurred_at": datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        "source_type": "test.source",
        "source_id": "source-1",
        "session_id": "session-1",
        "sequence": 0,
    }
    base.update(overrides)
    return PeepEvent(**base)  # type: ignore[arg-type]


def test_valid_event_passes_validation() -> None:
    validate_event(make_event())


def test_empty_event_id_raises() -> None:
    event = make_event(event_id="")
    try:
        validate_event(event)
    except ValueError as exc:
        assert str(exc) == "event_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_event_type_raises() -> None:
    event = make_event(event_type="")
    try:
        validate_event(event)
    except ValueError as exc:
        assert str(exc) == "event_type must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_session_id_raises() -> None:
    event = make_event(session_id="")
    try:
        validate_event(event)
    except ValueError as exc:
        assert str(exc) == "session_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_negative_sequence_raises() -> None:
    event = make_event(sequence=-1)
    try:
        validate_event(event)
    except ValueError as exc:
        assert str(exc) == "sequence must be greater than or equal to 0"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_schema_version_raises() -> None:
    event = make_event(schema_version=2)
    try:
        validate_event(event)
    except ValueError as exc:
        assert str(exc) == "schema_version must equal 1"
    else:
        raise AssertionError("expected ValueError")


def test_payload_default_is_empty_dict() -> None:
    event = make_event()
    assert event.payload == {}


def test_metadata_default_is_empty_dict() -> None:
    event = make_event()
    assert event.metadata == {}


def test_payload_default_per_instance() -> None:
    a = make_event()
    b = make_event()
    assert a.payload is not b.payload


def test_metadata_default_per_instance() -> None:
    a = make_event()
    b = make_event()
    assert a.metadata is not b.metadata


def test_frozen_event_rejects_assignment() -> None:
    event = make_event()
    try:
        event.event_id = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_event_constant_values() -> None:
    assert SESSION_STARTED == "session.started"
    assert SESSION_ENDED == "session.ended"
    assert PROCESS_STARTED == "process.started"
    assert PROCESS_EXITED == "process.exited"
    assert COMMAND_OBSERVED == "command.observed"
    assert COMMAND_COMPLETED == "command.completed"
    assert OUTPUT_STDOUT == "output.stdout"
    assert OUTPUT_STDERR == "output.stderr"
    assert EXECUTION_WARNING == "execution.warning"
    assert EXECUTION_ERROR == "execution.error"
    assert EXECUTION_INTERRUPTED == "execution.interrupted"
    assert PEEP_OUTPUT_TRUNCATED == "peep.output_truncated"
    assert PEEP_EVENT_DROPPED == "peep.event_dropped"
    assert PEEP_ADAPTER_FAILED == "peep.adapter_failed"


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.PeepEvent is PeepEvent
    assert peep.validate_event is validate_event
    assert peep.SESSION_STARTED is SESSION_STARTED
    assert peep.SESSION_ENDED is SESSION_ENDED
    assert peep.PROCESS_STARTED is PROCESS_STARTED
    assert peep.PROCESS_EXITED is PROCESS_EXITED
    assert peep.COMMAND_OBSERVED is COMMAND_OBSERVED
    assert peep.COMMAND_COMPLETED is COMMAND_COMPLETED
    assert peep.OUTPUT_STDOUT is OUTPUT_STDOUT
    assert peep.OUTPUT_STDERR is OUTPUT_STDERR
    assert peep.EXECUTION_WARNING is EXECUTION_WARNING
    assert peep.EXECUTION_ERROR is EXECUTION_ERROR
    assert peep.EXECUTION_INTERRUPTED is EXECUTION_INTERRUPTED
    assert peep.PEEP_OUTPUT_TRUNCATED is PEEP_OUTPUT_TRUNCATED
    assert peep.PEEP_EVENT_DROPPED is PEEP_EVENT_DROPPED
    assert peep.PEEP_ADAPTER_FAILED is PEEP_ADAPTER_FAILED
