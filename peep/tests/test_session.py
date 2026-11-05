from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import peep
from peep.session import (
    SESSION_STATE_ACTIVE,
    SESSION_STATE_CREATED,
    SESSION_STATE_ENDED,
    SESSION_STATE_FAILED,
    PeepSession,
    validate_session,
)


def make_session(**overrides: object) -> PeepSession:
    base: dict[str, object] = {
        "session_id": "session-1",
        "created_at": datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        "last_activity_at": datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
        "state": SESSION_STATE_CREATED,
    }
    base.update(overrides)
    return PeepSession(**base)  # type: ignore[arg-type]


def test_valid_session_passes_validation() -> None:
    validate_session(make_session())


def test_empty_session_id_raises() -> None:
    session = make_session(session_id="")
    try:
        validate_session(session)
    except ValueError as exc:
        assert str(exc) == "session_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_empty_state_raises() -> None:
    session = make_session(state="")
    try:
        validate_session(session)
    except ValueError as exc:
        assert str(exc) == "state must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_state_raises() -> None:
    session = make_session(state="unknown")
    try:
        validate_session(session)
    except ValueError as exc:
        assert str(exc) == "invalid session state"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_schema_version_raises() -> None:
    session = make_session(schema_version=2)
    try:
        validate_session(session)
    except ValueError as exc:
        assert str(exc) == "schema_version must equal 1"
    else:
        raise AssertionError("expected ValueError")


def test_metadata_default_is_empty_dict() -> None:
    session = make_session()
    assert session.metadata == {}


def test_metadata_default_per_instance() -> None:
    a = make_session()
    b = make_session()
    assert a.metadata is not b.metadata


def test_frozen_session_rejects_assignment() -> None:
    session = make_session()
    try:
        session.session_id = "other"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_session_state_constants() -> None:
    assert SESSION_STATE_CREATED == "created"
    assert SESSION_STATE_ACTIVE == "active"
    assert SESSION_STATE_ENDED == "ended"
    assert SESSION_STATE_FAILED == "failed"


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.PeepSession is PeepSession
    assert peep.validate_session is validate_session
    assert peep.SESSION_STATE_CREATED is SESSION_STATE_CREATED
    assert peep.SESSION_STATE_ACTIVE is SESSION_STATE_ACTIVE
    assert peep.SESSION_STATE_ENDED is SESSION_STATE_ENDED
    assert peep.SESSION_STATE_FAILED is SESSION_STATE_FAILED


def test_state_event_collision_prevented() -> None:
    assert peep.SESSION_STATE_ENDED == "ended"
    assert peep.SESSION_ENDED == "session.ended"
    assert peep.SESSION_STATE_ENDED != peep.SESSION_ENDED
