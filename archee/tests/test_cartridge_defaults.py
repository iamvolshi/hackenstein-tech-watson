"""Tests for minimal cartridge-owned defaults honored by request assembly.

Precedence for sampling defaults:
    explicit call argument > cartridge descriptor default > assembler default.
"""

from __future__ import annotations

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor, CartridgeDescriptorError
from backend.arche.cartridge_registry import CartridgeRegistry
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _engine_with(descriptor: CartridgeDescriptor) -> ARCHEngine:
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    return engine


def test_cartridge_default_temperature_used_when_not_passed():
    engine = _engine_with(CartridgeDescriptor(id="brunel", name="Brunel", default_temperature=0.15))
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.temperature == 0.15


def test_explicit_temperature_overrides_cartridge_default():
    engine = _engine_with(CartridgeDescriptor(id="brunel", name="Brunel", default_temperature=0.15))
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello", temperature=0.9)

    assert request.temperature == 0.9


def test_assembler_default_temperature_when_no_cartridge_default():
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    # Falls back to the request assembler default.
    assert request.temperature == 0.7


def test_cartridge_default_max_tokens_used_when_not_passed():
    engine = _engine_with(CartridgeDescriptor(id="brunel", name="Brunel", default_max_tokens=256))
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.max_tokens == 256


def test_explicit_max_tokens_overrides_cartridge_default():
    engine = _engine_with(CartridgeDescriptor(id="brunel", name="Brunel", default_max_tokens=256))
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello", max_tokens=64)

    assert request.max_tokens == 64


def test_no_max_tokens_default_leaves_none():
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.max_tokens is None


def test_system_prompt_takes_priority_over_identity_fallback():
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


def test_invalid_default_temperature_fails_safely():
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="brunel", default_temperature="hot")


def test_invalid_default_max_tokens_fails_safely():
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="brunel", default_max_tokens=0)

    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="brunel", default_max_tokens=-5)

    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="brunel", default_max_tokens=1.5)


def test_invalid_system_prompt_fails_safely():
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="brunel", system_prompt=123)


def test_mock_turn_remains_deterministic_with_defaults():
    descriptor = CartridgeDescriptor(
        id="brunel",
        name="Brunel",
        default_temperature=0.2,
        default_max_tokens=128,
    )
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    provider = MockProvider(MockProviderConfig(default_response="Hello! I am Brunel."))
    first = engine.run_session_turn(session.session_id, "Hello", provider)
    second = engine.run_session_turn(session.session_id, "Hello", provider)

    assert first.content == "Hello! I am Brunel." == second.content
    assert first.metadata["no_api_call"] is True


def test_session_does_not_duplicate_cartridge_meaning():
    descriptor = CartridgeDescriptor(
        id="brunel",
        name="Brunel",
        system_prompt="You are Brunel.",
        default_temperature=0.2,
        default_max_tokens=128,
    )
    engine = _engine_with(descriptor)
    session = engine.create_session(cartridge_id="brunel")

    # Session remains a runtime binding: it keeps the cartridge id only, not the
    # cartridge's declared defaults/meaning.
    assert session.cartridge_id == "brunel"
    assert "system_prompt" not in session.metadata
    assert "default_temperature" not in session.metadata
    assert "default_max_tokens" not in session.metadata
