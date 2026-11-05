"""Tests for the engine boot + cartridge selection boundary slice.

Covers:
- engine boots successfully
- registry exposes/selects available cartridges
- engine creates a session bound to a selected cartridge
- unknown / unavailable cartridge ids fail safely
- sessions require a booted engine
- the mock BRUNEL turn still works after cartridge/session binding
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from backend.arche.ARCHEngine import ARCHEngine, EngineNotBootedError
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import (
    CartridgeRegistry,
    CartridgeUnavailableError,
    UnknownCartridgeError,
    default_cartridge_registry,
)
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.request_assembler import AssemblerContext, assemble_provider_request
from backend.arche.session_store import Session


def test_engine_boots_and_reports_available_cartridges():
    engine = ARCHEngine()
    status = engine.boot()

    assert engine.booted is True
    assert status.booted is True
    assert "brunel" in engine.available_cartridges()


def test_default_registry_lists_and_selects_cartridge():
    registry = default_cartridge_registry()

    assert registry.available_ids() == ("brunel",)
    assert registry.is_available("brunel") is True

    descriptor = registry.select("brunel")
    assert isinstance(descriptor, CartridgeDescriptor)
    assert descriptor.id == "brunel"


def test_registry_select_is_case_and_whitespace_insensitive():
    registry = default_cartridge_registry()

    assert registry.select("  BRUNEL  ").id == "brunel"


def test_engine_creates_session_bound_to_selected_cartridge():
    engine = ARCHEngine()
    engine.boot()

    session = engine.create_session(cartridge_id="brunel", metadata={"origin": "test"})

    assert isinstance(session, Session)
    assert session.cartridge_id == "brunel"
    assert session.metadata["origin"] == "test"
    assert engine.get_session(session.session_id) is session


def test_create_session_requires_boot():
    engine = ARCHEngine()

    with pytest.raises(EngineNotBootedError):
        engine.create_session(cartridge_id="brunel")


def test_unknown_cartridge_id_fails_safely():
    engine = ARCHEngine()
    engine.boot()

    with pytest.raises(UnknownCartridgeError):
        engine.select_cartridge("does-not-exist")

    with pytest.raises(UnknownCartridgeError):
        engine.create_session(cartridge_id="does-not-exist")

    # A failed selection must not create a session.
    assert engine.sessions.list_sessions() == []


def test_unavailable_cartridge_fails_safely():
    registry = CartridgeRegistry()
    registry.register(CartridgeDescriptor(id="parked", name="Parked", active=False))
    engine = ARCHEngine(registry=registry)
    engine.boot()

    assert "parked" not in engine.available_cartridges()

    with pytest.raises(CartridgeUnavailableError):
        engine.create_session(cartridge_id="parked")


def test_mock_brunel_turn_after_cartridge_session_binding():
    engine = ARCHEngine()
    engine.boot()

    session = engine.create_session(cartridge_id="brunel")
    cartridge = engine.select_cartridge("brunel")

    packet_id = f"turn-{uuid4()}"
    ctx = AssemblerContext(
        packet_id=packet_id,
        user_input="Hello",
        cartridge=cartridge,
        session_metadata={"session_id": session.session_id},
    )
    request = assemble_provider_request(ctx)
    assert "Hello" in request.prompt
    assert "Brunel" in (request.system_prompt or "")

    provider = MockProvider(MockProviderConfig(default_response="Hello! I am Brunel."))
    response = provider.generate(request)

    assert response.packet_id == packet_id
    assert response.content == "Hello! I am Brunel."
    assert response.metadata["no_api_call"] is True
