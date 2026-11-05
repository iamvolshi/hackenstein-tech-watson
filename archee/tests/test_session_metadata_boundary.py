"""Tests for the minimal session metadata boundary.

Covers: default empty metadata; stored/validated metadata; copy-protection of the
input dict and of the exposed read-only mapping; safe rejection of bad shapes;
and non-interference with cartridge binding, context policy, and turn recording.
"""

from __future__ import annotations

import json

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_registry import CartridgeRegistry
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.session_context import SessionContextPolicy
from backend.arche.session_metadata import (
    SessionMetadataError,
    normalize_session_metadata,
)


def _engine() -> ARCHEngine:
    engine = ARCHEngine()
    engine.boot()
    return engine


def _provider() -> MockProvider:
    return MockProvider(MockProviderConfig())


# --- normalize helper --------------------------------------------------------


def test_normalize_none_is_empty():
    assert dict(normalize_session_metadata(None)) == {}


def test_normalize_accepts_simple_values():
    result = normalize_session_metadata(
        {"s": "x", "i": 1, "f": 1.5, "b": True, "n": None}
    )
    assert dict(result) == {"s": "x", "i": 1, "f": 1.5, "b": True, "n": None}


def test_normalize_returns_read_only_mapping():
    result = normalize_session_metadata({"a": 1})
    with pytest.raises(TypeError):
        result["a"] = 2  # type: ignore[index]


# --- engine create_session ---------------------------------------------------


def test_create_session_defaults_metadata_empty():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel")
    assert dict(session.metadata) == {}


def test_create_session_stores_metadata():
    engine = _engine()
    session = engine.create_session(
        cartridge_id="brunel", metadata={"source": "test", "label": "local-dev"}
    )
    assert session.metadata["source"] == "test"
    assert session.metadata["label"] == "local-dev"


def test_get_session_preserves_metadata():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel", metadata={"source": "test"})
    fetched = engine.get_session(session.session_id)
    assert fetched is not None
    assert fetched.metadata["source"] == "test"


def test_metadata_input_is_copy_protected():
    engine = _engine()
    metadata = {"source": "test"}
    session = engine.create_session(cartridge_id="brunel", metadata=metadata)
    metadata["source"] = "mutated"
    assert session.metadata["source"] == "test"


def test_exposed_metadata_is_not_mutable():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel", metadata={"source": "test"})
    with pytest.raises(TypeError):
        session.metadata["source"] = "mutated"  # type: ignore[index]


# --- validation --------------------------------------------------------------


def test_metadata_must_be_a_mapping():
    engine = _engine()
    with pytest.raises(SessionMetadataError):
        engine.create_session(cartridge_id="brunel", metadata=["not", "a", "mapping"])


def test_metadata_keys_must_be_strings():
    engine = _engine()
    with pytest.raises(SessionMetadataError):
        engine.create_session(cartridge_id="brunel", metadata={1: "x"})


@pytest.mark.parametrize("bad_value", [["a"], {"nested": 1}, object()])
def test_metadata_rejects_unsupported_values(bad_value):
    engine = _engine()
    with pytest.raises(SessionMetadataError):
        engine.create_session(cartridge_id="brunel", metadata={"k": bad_value})


# --- non-interference --------------------------------------------------------


def test_metadata_does_not_affect_cartridge_binding():
    engine = _engine()
    session = engine.create_session(
        cartridge_id="brunel", metadata={"cartridge_id": "not-brunel"}
    )
    assert session.cartridge_id == "brunel"


def test_metadata_works_with_cartridge_default_context_policy():
    descriptor = CartridgeDescriptor(id="demo", name="Demo", default_history_limit=2)
    registry = CartridgeRegistry()
    registry.register(descriptor)
    engine = ARCHEngine(registry=registry)
    engine.boot()

    session = engine.create_session(cartridge_id="demo", metadata={"source": "test"})

    assert session.context_policy == SessionContextPolicy(history_limit=2)
    assert session.metadata["source"] == "test"


def test_metadata_works_with_manifest_loaded_session(tmp_path):
    manifest = {"cartridges": [{"id": "atlas", "name": "Atlas"}]}
    path = tmp_path / "m.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    engine = ARCHEngine(cartridge_manifest_path=path)
    engine.boot()
    session = engine.create_session(cartridge_id="atlas", metadata={"source": "manifest"})

    assert session.cartridge_id == "atlas"
    assert session.metadata["source"] == "manifest"


def test_run_session_turn_records_with_metadata_bearing_session():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel", metadata={"source": "test"})
    provider = _provider()

    engine.run_session_turn(session.session_id, "hello", provider)

    turns = engine.session_turns(session.session_id)
    assert len(turns) == 1
    assert turns[0].user_message == "hello"


def test_mock_turn_remains_deterministic_with_metadata():
    engine = _engine()
    session = engine.create_session(cartridge_id="brunel", metadata={"source": "test"})
    provider = _provider()

    first = engine.run_session_turn(session.session_id, "hello", provider)
    second = engine.run_session_turn(session.session_id, "hello", provider)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
