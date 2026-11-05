from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

import peep
from peep.events import SESSION_STARTED, PeepEvent, validate_event
from peep.factory import EventFactory


def _factory(**overrides: object) -> EventFactory:
    base: dict[str, object] = {
        "session_id": "session-1",
        "source_type": "powershell",
        "source_id": "host-1",
    }
    base.update(overrides)
    return EventFactory(**base)  # type: ignore[arg-type]


def test_valid_constructor() -> None:
    factory = _factory()
    assert factory is not None


def test_empty_session_id_raises() -> None:
    try:
        _factory(session_id="")
    except ValueError as exc:
        assert str(exc) == "session_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_source_type_raises() -> None:
    try:
        _factory(source_type="")
    except ValueError as exc:
        assert str(exc) == "source_type must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_source_id_raises() -> None:
    try:
        _factory(source_id="")
    except ValueError as exc:
        assert str(exc) == "source_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_negative_starting_sequence_raises() -> None:
    try:
        _factory(starting_sequence=-1)
    except ValueError as exc:
        assert str(exc) == "starting_sequence must be greater than or equal to 0"
    else:
        raise AssertionError("expected ValueError")


def test_created_object_is_peep_event() -> None:
    event = _factory().create(SESSION_STARTED)
    assert isinstance(event, PeepEvent)


def test_created_event_passes_validation() -> None:
    event = _factory().create(SESSION_STARTED)
    validate_event(event)


def test_generated_event_id_is_valid_uuid() -> None:
    event = _factory().create(SESSION_STARTED)
    UUID(event.event_id)


def test_separate_events_receive_different_ids() -> None:
    factory = _factory()
    first = factory.create(SESSION_STARTED)
    second = factory.create(SESSION_STARTED)
    assert first.event_id != second.event_id


def test_occurrence_timestamp_is_timezone_aware() -> None:
    event = _factory().create(SESSION_STARTED)
    assert event.occurred_at.tzinfo is not None


def test_occurrence_timestamp_uses_utc() -> None:
    event = _factory().create(SESSION_STARTED)
    assert event.occurred_at.utcoffset() == timedelta(0)


def test_session_id_preserved() -> None:
    event = _factory(session_id="sess-abc").create(SESSION_STARTED)
    assert event.session_id == "sess-abc"


def test_source_type_preserved() -> None:
    event = _factory(source_type="powershell").create(SESSION_STARTED)
    assert event.source_type == "powershell"


def test_source_id_preserved() -> None:
    event = _factory(source_id="host-99").create(SESSION_STARTED)
    assert event.source_id == "host-99"


def test_event_type_preserved() -> None:
    event = _factory().create("custom.type")
    assert event.event_type == "custom.type"


def test_default_sequence_begins_at_zero() -> None:
    event = _factory().create(SESSION_STARTED)
    assert event.sequence == 0


def test_successful_creation_increments_sequence() -> None:
    factory = _factory()
    sequences = [
        factory.create(SESSION_STARTED).sequence for _ in range(4)
    ]
    assert sequences == [0, 1, 2, 3]


def test_custom_starting_sequence_honored() -> None:
    factory = _factory(starting_sequence=42)
    sequences = [
        factory.create(SESSION_STARTED).sequence for _ in range(3)
    ]
    assert sequences == [42, 43, 44]


def test_failed_creation_does_not_consume_sequence() -> None:
    factory = _factory()
    first = factory.create(SESSION_STARTED)
    with pytest.raises(ValueError):
        factory.create("")
    third = factory.create(SESSION_STARTED)
    assert first.sequence == 0
    assert third.sequence == 1


def test_default_payload_is_empty_dict() -> None:
    event = _factory().create(SESSION_STARTED)
    assert event.payload == {}


def test_default_metadata_is_empty_dict() -> None:
    event = _factory().create(SESSION_STARTED)
    assert event.metadata == {}


def test_separate_events_do_not_share_payload_dicts() -> None:
    factory = _factory()
    first = factory.create(SESSION_STARTED)
    second = factory.create(SESSION_STARTED)
    assert first.payload is not second.payload


def test_separate_events_do_not_share_metadata_dicts() -> None:
    factory = _factory()
    first = factory.create(SESSION_STARTED)
    second = factory.create(SESSION_STARTED)
    assert first.metadata is not second.metadata


def test_supplied_payload_round_trips() -> None:
    payload: dict[str, Any] = {"command": "ls", "cwd": "/tmp"}
    event = _factory().create(SESSION_STARTED, payload=payload)
    assert event.payload == payload


def test_supplied_metadata_round_trips() -> None:
    metadata: dict[str, Any] = {"user": "ops"}
    event = _factory().create(SESSION_STARTED, metadata=metadata)
    assert event.metadata == metadata


def test_supplied_payload_is_shallow_copied() -> None:
    payload: dict[str, Any] = {"a": 1}
    factory = _factory()
    event = factory.create(SESSION_STARTED, payload=payload)
    assert event.payload is not payload


def test_supplied_metadata_is_shallow_copied() -> None:
    metadata: dict[str, Any] = {"a": 1}
    factory = _factory()
    event = factory.create(SESSION_STARTED, metadata=metadata)
    assert event.metadata is not metadata


def test_package_export_references_canonical_factory() -> None:
    assert peep.EventFactory is EventFactory


def test_session_id_returns_constructor_value() -> None:
    factory = _factory(session_id="sess-xyz")
    assert factory.session_id == "sess-xyz"


def test_session_id_cannot_be_assigned() -> None:
    factory = _factory()
    try:
        factory.session_id = "other"  # type: ignore[misc]
    except AttributeError:
        pass
    else:
        raise AssertionError("expected AttributeError")
