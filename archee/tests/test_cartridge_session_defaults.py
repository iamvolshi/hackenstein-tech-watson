"""Tests for minimal cartridge-owned default session context policy.

Covers: descriptor `default_history_limit` (accept/validate); manifest loader
support; session created from a cartridge receiving a default context policy;
request assembly using that default; request-time overrides winning; and the
conservative no-default behavior remaining unchanged.
"""

from __future__ import annotations

import json

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor, CartridgeDescriptorError
from backend.arche.cartridge_loader import (
    CartridgeManifestError,
    load_cartridge_manifest,
)
from backend.arche.cartridge_registry import CartridgeRegistry
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.session_context import SessionContextPolicy


def _provider() -> MockProvider:
    # Non-echo (fixed response) so a prior turn's recorded response text does not
    # itself contain earlier "User:" history lines, keeping window assertions clean.
    return MockProvider(MockProviderConfig())


def _engine_with(descriptor: CartridgeDescriptor) -> ARCHEngine:
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()
    return engine


def _seed(engine: ARCHEngine, session_id: str, messages: list[str]) -> None:
    provider = _provider()
    for message in messages:
        engine.run_session_turn(session_id, message, provider)


# --- descriptor field --------------------------------------------------------


def test_descriptor_accepts_default_history_limit():
    descriptor = CartridgeDescriptor(id="demo", name="Demo", default_history_limit=2)
    assert descriptor.default_history_limit == 2


def test_descriptor_default_history_limit_defaults_to_none():
    assert CartridgeDescriptor(id="demo", name="Demo").default_history_limit is None


@pytest.mark.parametrize("bad", [-1, -5])
def test_descriptor_rejects_negative_default_history_limit(bad):
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=bad)


@pytest.mark.parametrize("bad", ["2", 1.5])
def test_descriptor_rejects_non_int_default_history_limit(bad):
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=bad)


def test_descriptor_rejects_bool_default_history_limit():
    with pytest.raises(CartridgeDescriptorError):
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=True)


# --- manifest loader ---------------------------------------------------------


def test_manifest_loader_accepts_default_history_limit(tmp_path):
    manifest = {"cartridges": [{"id": "demo", "name": "Demo", "default_history_limit": 3}]}
    path = tmp_path / "m.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    descriptors = load_cartridge_manifest(path)

    assert descriptors[0].default_history_limit == 3


def test_manifest_loader_rejects_invalid_default_history_limit(tmp_path):
    manifest = {"cartridges": [{"id": "demo", "name": "Demo", "default_history_limit": -1}]}
    path = tmp_path / "m.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


# --- session default policy --------------------------------------------------


def test_session_receives_default_context_policy():
    engine = _engine_with(
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=2)
    )
    session = engine.create_session(cartridge_id="demo")

    assert session.context_policy == SessionContextPolicy(history_limit=2)


def test_session_without_cartridge_default_has_no_policy():
    engine = _engine_with(CartridgeDescriptor(id="demo", name="Demo"))
    session = engine.create_session(cartridge_id="demo")

    assert session.context_policy is None


def test_assembly_uses_session_default_history_limit():
    engine = _engine_with(
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=1)
    )
    session = engine.create_session(cartridge_id="demo")
    _seed(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(session.session_id, "third")

    assert "User: second" in request.prompt
    assert "User: first" not in request.prompt


def test_explicit_history_limit_overrides_session_default():
    engine = _engine_with(
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=5)
    )
    session = engine.create_session(cartridge_id="demo")
    _seed(engine, session.session_id, ["first", "second"])

    # history_limit=0 must win over the cartridge default of 5.
    request = engine.assemble_session_request(session.session_id, "third", history_limit=0)

    assert "Conversation so far:" not in request.prompt


def test_explicit_context_policy_overrides_session_default():
    engine = _engine_with(
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=5)
    )
    session = engine.create_session(cartridge_id="demo")
    _seed(engine, session.session_id, ["first", "second", "third"])

    request = engine.assemble_session_request(
        session.session_id,
        "fourth",
        context_policy=SessionContextPolicy(history_limit=1),
    )

    assert "User: third" in request.prompt
    assert "User: second" not in request.prompt


def test_cartridge_without_default_keeps_zero_behavior():
    engine = _engine_with(CartridgeDescriptor(id="demo", name="Demo"))
    session = engine.create_session(cartridge_id="demo")
    _seed(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "second")

    assert "Conversation so far:" not in request.prompt


def test_default_brunel_remains_conservative():
    engine = ARCHEngine()
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")
    _seed(engine, session.session_id, ["first"])

    request = engine.assemble_session_request(session.session_id, "second")

    assert session.context_policy is None
    assert "Conversation so far:" not in request.prompt


def test_manifest_boot_applies_default_history_limit(tmp_path):
    manifest = {"cartridges": [{"id": "demo", "name": "Demo", "default_history_limit": 1}]}
    path = tmp_path / "m.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    engine = ARCHEngine(cartridge_manifest_path=path)
    engine.boot()
    session = engine.create_session(cartridge_id="demo")
    _seed(engine, session.session_id, ["first", "second"])

    request = engine.assemble_session_request(session.session_id, "third")

    assert "User: second" in request.prompt
    assert "User: first" not in request.prompt


def test_mock_turn_remains_deterministic_with_session_default():
    engine = _engine_with(
        CartridgeDescriptor(id="demo", name="Demo", default_history_limit=1)
    )
    session = engine.create_session(cartridge_id="demo")
    provider = _provider()
    engine.run_session_turn(session.session_id, "seed", provider)

    r1 = engine.assemble_session_request(session.session_id, "again")
    r2 = engine.assemble_session_request(session.session_id, "again")
    first = provider.generate(r1)
    second = provider.generate(r2)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
