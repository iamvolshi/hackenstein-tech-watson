"""Tests for bounded prior-turn context during request assembly.

Covers: default/zero history includes nothing; bounded windows include the most
recent prior turns oldest-to-newest; the current message is never duplicated into
history; run_session_turn forwards history_limit; failed turns never appear;
manifest cartridges still get history; invalid history_limit fails safely; and
MockProvider stays deterministic.
"""

from __future__ import annotations

import json

import pytest

from backend.arche.ARCHEngine import ARCHEngine, SessionNotFoundError
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _engine() -> ARCHEngine:
    engine = ARCHEngine()
    engine.boot()
    return engine


def _provider() -> MockProvider:
    return MockProvider(MockProviderConfig(echo_prompt=True))


def _seed_turns(engine: ARCHEngine, session_id: str, messages: list[str]) -> None:
    provider = _provider()
    for message in messages:
        engine.run_session_turn(session_id, message, provider)


def test_default_history_limit_includes_no_prior_turns():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(session.session_id, "third")

    assert "Conversation so far:" not in request.prompt
    assert "first" not in request.prompt
    assert "third" in request.prompt


def test_history_limit_zero_includes_no_prior_turns():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "second", history_limit=0)

    assert "Conversation so far:" not in request.prompt


def test_history_limit_one_includes_only_most_recent_prior_turn():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(session.session_id, "third", history_limit=1)

    assert "Conversation so far:" in request.prompt
    assert "User: second" in request.prompt
    # Older turn falls outside the window.
    assert "User: first" not in request.prompt


def test_history_limit_two_includes_two_most_recent_in_order():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first", "second", "third"])

    request = engine.assemble_session_request(session.session_id, "fourth", history_limit=2)

    assert "User: first" not in request.prompt
    # Oldest-to-newest within the window: "second" precedes "third".
    assert request.prompt.index("User: second") < request.prompt.index("User: third")


def test_current_message_not_duplicated_into_history():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "current", history_limit=5)

    # The current message appears once (as the trailing prompt), not in history.
    assert request.prompt.count("current") == 1
    assert "User: current" not in request.prompt


def test_run_session_turn_forwards_history_limit():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()
    engine.run_session_turn(session.session_id, "first", provider)

    response = engine.run_session_turn(
        session.session_id, "second", provider, history_limit=1
    )

    # MockProvider echoes the prompt, so prior context shows up in the response.
    assert "User: first" in response.content


def test_failed_turn_is_not_included_in_later_context():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()
    engine.run_session_turn(session.session_id, "ok-one", provider)

    class _BoomProvider(MockProvider):
        def generate(self, request):
            raise RuntimeError("provider blew up")

    with pytest.raises(RuntimeError):
        engine.run_session_turn(session.session_id, "doomed", _BoomProvider(MockProviderConfig()))

    request = engine.assemble_session_request(session.session_id, "next", history_limit=5)
    assert "doomed" not in request.prompt
    assert "User: ok-one" in request.prompt


def test_manifest_loaded_cartridge_gets_bounded_history(tmp_path):
    manifest = {"cartridges": [{"id": "atlas", "name": "Atlas"}]}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    engine = ARCHEngine(cartridge_manifest_path=path)
    engine.boot()
    session = engine.create_session(cartridge_id="atlas")
    _seed_turns(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "second", history_limit=1)

    assert "User: first" in request.prompt


@pytest.mark.parametrize("bad", [-1, -5])
def test_negative_history_limit_fails_safely(bad):
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    with pytest.raises(ValueError):
        engine.assemble_session_request(session.session_id, "hello", history_limit=bad)


@pytest.mark.parametrize("bad", ["2", 1.5, None])
def test_non_int_history_limit_fails_safely(bad):
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    with pytest.raises(ValueError):
        engine.assemble_session_request(session.session_id, "hello", history_limit=bad)


def test_bool_history_limit_fails_safely():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    with pytest.raises(ValueError):
        engine.assemble_session_request(session.session_id, "hello", history_limit=True)


def test_history_does_not_break_cartridge_defaults(tmp_path):
    from backend.arche.cartridge import CartridgeDescriptor
    from backend.arche.cartridge_registry import CartridgeRegistry

    descriptor = CartridgeDescriptor(
        id="brunel",
        name="Brunel",
        system_prompt="You are Brunel.",
        default_temperature=0.3,
        default_max_tokens=128,
    )
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "second", history_limit=1)

    assert request.system_prompt.startswith("You are Brunel.")
    assert request.temperature == 0.3
    assert request.max_tokens == 128


def test_mock_turn_remains_deterministic_with_history():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    provider = _provider()
    engine.run_session_turn(session.session_id, "seed", provider)

    # Two identical assemblies (no recording in between) yield identical output.
    r1 = engine.assemble_session_request(session.session_id, "again", history_limit=1)
    r2 = engine.assemble_session_request(session.session_id, "again", history_limit=1)
    first = provider.generate(r1)
    second = provider.generate(r2)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content


def test_session_turns_read_api_still_works():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    _seed_turns(engine, session.session_id, ["first", "second"])

    turns = engine.session_turns(session.session_id)
    assert [t.user_message for t in turns] == ["first", "second"]

    with pytest.raises(SessionNotFoundError):
        engine.session_turns("nope")
