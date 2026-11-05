"""Tests for cartridge-bound request assembly.

Covers the boundary: session.cartridge_id -> registry selection -> descriptor ->
request assembly, plus safe failure paths and MockProvider determinism.
"""

from __future__ import annotations

import pytest

from backend.arche.ARCHEngine import (
    ARCHEngine,
    EngineNotBootedError,
    SessionNotFoundError,
)
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import (
    CartridgeRegistry,
    CartridgeUnavailableError,
    UnknownCartridgeError,
)
from backend.arche.providers.base import ProviderRequest
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _engine_with(descriptor: CartridgeDescriptor) -> ARCHEngine:
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    return engine


def test_assembly_uses_session_bound_cartridge_descriptor():
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert isinstance(request, ProviderRequest)
    assert "Hello" in request.prompt
    # Default cartridge material (identity) flows into the system prompt.
    assert "Brunel" in (request.system_prompt or "")
    # Session identity is carried through as context.
    assert session.session_id in request.prompt


def test_assembly_uses_cartridge_owned_system_prompt():
    descriptor = CartridgeDescriptor(
        id="brunel",
        name="Brunel",
        system_prompt="You are Brunel, an engineer of endurance.",
    )
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.system_prompt.startswith("You are Brunel, an engineer of endurance.")
    assert "[State: Grounded Anchor]" in request.system_prompt


def test_run_session_turn_uses_selected_cartridge_material():
    descriptor = CartridgeDescriptor(id="brunel", name="Brunel")
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    provider = MockProvider(MockProviderConfig(echo_prompt=True))
    first = engine.run_session_turn(session.session_id, "Hello", provider)
    second = engine.run_session_turn(session.session_id, "Hello", provider)

    assert first.metadata["no_api_call"] is True
    assert "Hello" in first.content
    # MockProvider stays deterministic for identical input.
    assert first.content == second.content


def test_resolve_session_cartridge_returns_descriptor():
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    descriptor = engine.resolve_session_cartridge(session.session_id)

    assert isinstance(descriptor, CartridgeDescriptor)
    assert descriptor.id == "brunel"


def test_assembly_requires_boot():
    engine = ARCHEngine()
    session = engine.sessions.create_session(cartridge_id="brunel")

    with pytest.raises(EngineNotBootedError):
        engine.assemble_session_request(session.session_id, "Hello")


def test_assembly_unknown_session_fails_safely():
    engine = ARCHEngine()
    engine.boot()

    with pytest.raises(SessionNotFoundError):
        engine.assemble_session_request("no-such-session", "Hello")


def test_assembly_unknown_cartridge_on_session_fails_safely():
    engine = ARCHEngine()
    engine.boot()
    # Session bound to a cartridge the registry does not know about.
    orphan = engine.sessions.create_session(cartridge_id="ghost")

    with pytest.raises(UnknownCartridgeError):
        engine.assemble_session_request(orphan.session_id, "Hello")


def test_assembly_unavailable_cartridge_on_session_fails_safely():
    registry = CartridgeRegistry()
    registry.register(CartridgeDescriptor(id="parked", name="Parked", active=False))
    engine = ARCHEngine(registry=registry)
    engine.boot()
    parked_session = engine.sessions.create_session(cartridge_id="parked")

    with pytest.raises(CartridgeUnavailableError):
        engine.assemble_session_request(parked_session.session_id, "Hello")


def test_run_session_turn_provider_failure_raises_without_legacy_fallback():
    """Provider failure must propagate — no hidden fallback to legacy path."""
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    class FailingProvider(MockProvider):
        def generate(self, request):
            msg = "provider failure in test"
            raise RuntimeError(msg)

    with pytest.raises(RuntimeError, match="provider failure in test"):
        engine.run_session_turn(session.session_id, "Hello", FailingProvider())

    # No turn was recorded because execution never completed.
    assert len(engine.session_turns(session.session_id)) == 0
