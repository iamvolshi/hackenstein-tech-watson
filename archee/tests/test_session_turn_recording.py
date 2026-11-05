"""Tests for minimal in-memory session turn recording.

Covers: successful turns append ordered records with session/cartridge ids,
message, and response content; failed turns record nothing; MockProvider stays
deterministic; and manifest-loaded cartridges record their loaded id.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.arche.ARCHEngine import (
    ARCHEngine,
    EngineNotBootedError,
    SessionNotFoundError,
)
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import CartridgeRegistry, UnknownCartridgeError
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.session_turn import SessionTurn


def _engine() -> ARCHEngine:
    engine = ARCHEngine()
    engine.boot()
    return engine


def _provider() -> MockProvider:
    return MockProvider(MockProviderConfig(echo_prompt=True))


def test_successful_turn_records_one_turn():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")

    engine.run_session_turn(session.session_id, "hello", _provider())

    turns = engine.session_turns(session.session_id)
    assert len(turns) == 1
    assert isinstance(turns[0], SessionTurn)


def test_recorded_turn_includes_session_and_cartridge_ids():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")

    engine.run_session_turn(session.session_id, "hello", _provider())
    turn = engine.session_turns(session.session_id)[0]

    assert turn.session_id == session.session_id
    assert turn.cartridge_id == "brunel"


def test_recorded_turn_includes_message_and_response_content():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")

    response = engine.run_session_turn(session.session_id, "hello", _provider())
    turn = engine.session_turns(session.session_id)[0]

    assert turn.user_message == "hello"
    assert turn.response_content == response.content


def test_multiple_turns_preserve_order():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()

    engine.run_session_turn(session.session_id, "first", provider)
    engine.run_session_turn(session.session_id, "second", provider)
    engine.run_session_turn(session.session_id, "third", provider)

    turns = engine.session_turns(session.session_id)
    assert [t.index for t in turns] == [0, 1, 2]
    assert [t.user_message for t in turns] == ["first", "second", "third"]


def test_failed_assembly_before_boot_records_no_turn():
    engine = ARCHEngine()
    session = engine.sessions.create_session(cartridge_id="brunel")

    with pytest.raises(EngineNotBootedError):
        engine.run_session_turn(session.session_id, "hello", _provider())

    assert session.turns == []


def test_unknown_session_records_no_turn():
    engine = _engine()

    with pytest.raises(SessionNotFoundError):
        engine.run_session_turn("no-such-session", "hello", _provider())


def test_unknown_cartridge_on_session_records_no_turn():
    engine = _engine()
    orphan = engine.sessions.create_session(cartridge_id="ghost")

    with pytest.raises(UnknownCartridgeError):
        engine.run_session_turn(orphan.session_id, "hello", _provider())

    assert engine.session_turns(orphan.session_id) == ()


def test_session_turns_unknown_session_fails_safely():
    engine = _engine()
    with pytest.raises(SessionNotFoundError):
        engine.session_turns("no-such-session")


def test_mock_turn_remains_deterministic_with_recording():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()

    first = engine.run_session_turn(session.session_id, "hello", provider)
    second = engine.run_session_turn(session.session_id, "hello", provider)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
    # Determinism of the provider does not suppress independent recording.
    assert len(engine.session_turns(session.session_id)) == 2


def test_manifest_loaded_cartridge_records_loaded_id(tmp_path):
    manifest = {"cartridges": [{"id": "atlas", "name": "Atlas"}]}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    engine = ARCHEngine(cartridge_manifest_path=path)
    engine.boot()
    session = engine.create_session(cartridge_id="atlas")

    engine.run_session_turn(session.session_id, "hello", _provider())
    turn = engine.session_turns(session.session_id)[0]

    assert turn.cartridge_id == "atlas"


def test_recorded_turn_captures_request_params():
    descriptor = CartridgeDescriptor(
        id="brunel", name="Brunel", default_temperature=0.3, default_max_tokens=128
    )
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    engine.run_session_turn(session.session_id, "hello", _provider())
    turn = engine.session_turns(session.session_id)[0]

    assert turn.request_params["temperature"] == 0.3
    assert turn.request_params["max_tokens"] == 128
