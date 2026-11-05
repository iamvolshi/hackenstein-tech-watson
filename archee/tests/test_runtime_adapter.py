"""Tests for the session_turn adapter layer.

Verifies that ``run_session_turn()`` handles session loading, cartridge
resolution, history resolution, delegation to the canonical runtime,
and session recording — without re-testing the pipeline internals.
"""

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import CartridgeRegistry
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _engine_with(descriptor: CartridgeDescriptor) -> ARCHEngine:
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    return engine


def test_adapter_loads_session_and_cartridge_before_delegation():
    descriptor = CartridgeDescriptor(id="brunel", name="Brunel")
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    provider = MockProvider()
    result = engine.run_session_turn(session.session_id, "Hello", provider)

    assert result.content is not None


def test_adapter_records_turn_after_successful_execution():
    descriptor = CartridgeDescriptor(id="brunel", name="Brunel")
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    provider = MockProvider()
    engine.run_session_turn(session.session_id, "First turn", provider)
    engine.run_session_turn(session.session_id, "Second turn", provider)

    turns = engine.session_turns(session.session_id)
    assert len(turns) == 2
    assert turns[0].user_message == "First turn"
    assert turns[1].user_message == "Second turn"


def test_adapter_uses_cartridge_default_temperature():
    descriptor = CartridgeDescriptor(
        id="brunel", name="Brunel", default_temperature=0.3
    )
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    engine.run_session_turn(session.session_id, "Hello", MockProvider())
    turn = engine.session_turns(session.session_id)[0]

    assert turn.request_params["temperature"] == 0.3


def test_adapter_respects_explicit_temperature_override():
    descriptor = CartridgeDescriptor(
        id="brunel", name="Brunel", default_temperature=0.3
    )
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    engine.run_session_turn(
        session.session_id, "Hello", MockProvider(), temperature=0.9
    )
    turn = engine.session_turns(session.session_id)[0]

    assert turn.request_params["temperature"] == 0.9


def test_adapter_forwards_history_into_prompt():
    descriptor = CartridgeDescriptor(id="brunel", name="Brunel")
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    # Two prior turns establish history.
    provider = MockProvider(MockProviderConfig(echo_prompt=True))
    engine.run_session_turn(session.session_id, "First", provider)

    # Third turn with history_limit=2 includes prior context.
    third = engine.run_session_turn(
        session.session_id, "Third", provider, history_limit=2
    )

    # Echo prompt includes the full assembled prompt.
    assert "First" in third.content


def test_adapter_requires_boot():
    engine = ARCHEngine()
    session = engine.sessions.create_session(cartridge_id="brunel")

    import pytest
    from backend.arche.ARCHEngine import EngineNotBootedError

    with pytest.raises(EngineNotBootedError):
        engine.run_session_turn(session.session_id, "Hello", MockProvider())


def test_adapter_requires_valid_session():
    engine = ARCHEngine()
    engine.boot()

    import pytest
    from backend.arche.ARCHEngine import SessionNotFoundError

    with pytest.raises(SessionNotFoundError):
        engine.run_session_turn("no-such-session", "Hello", MockProvider())
