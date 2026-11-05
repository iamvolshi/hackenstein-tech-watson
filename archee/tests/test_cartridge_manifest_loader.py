"""Tests for the minimal local cartridge manifest loader.

Covers: valid manifest -> descriptors/registry, selection through the existing
engine-owned boundary, loaded defaults affecting request assembly (with explicit
overrides winning), and safe failures for malformed manifests. MockProvider stays
deterministic.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.cartridge_loader import (
    CartridgeManifestError,
    load_cartridge_manifest,
    load_cartridge_registry,
)
from backend.arche.cartridge_registry import (
    CartridgeRegistry,
    default_cartridge_registry,
)
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _write(tmp_path: Path, document) -> Path:
    path = tmp_path / "manifest.json"
    if isinstance(document, str):
        path.write_text(document, encoding="utf-8")
    else:
        path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _valid_manifest() -> dict:
    return {
        "cartridges": [
            {
                "id": "brunel",
                "name": "Brunel",
                "active": True,
                "system_prompt": "You are Brunel, an engineer of endurance.",
                "default_temperature": 0.3,
                "default_max_tokens": 256,
            }
        ]
    }


def test_default_registry_still_exposes_brunel():
    registry = default_cartridge_registry()
    assert "brunel" in registry.available_ids()

    engine = ARCHEngine()
    engine.boot()
    assert "brunel" in engine.available_cartridges()


def test_valid_manifest_loads_descriptors(tmp_path):
    path = _write(tmp_path, _valid_manifest())

    descriptors = load_cartridge_manifest(path)

    assert len(descriptors) == 1
    descriptor = descriptors[0]
    assert isinstance(descriptor, CartridgeDescriptor)
    assert descriptor.id == "brunel"
    assert descriptor.default_temperature == 0.3


def test_bare_list_manifest_is_accepted(tmp_path):
    path = _write(tmp_path, _valid_manifest()["cartridges"])

    descriptors = load_cartridge_manifest(path)

    assert descriptors[0].id == "brunel"


def test_repo_sample_manifest_loads():
    sample = Path("backend/arche/cartridges/brunel.json")
    descriptors = load_cartridge_manifest(sample)
    assert [d.id for d in descriptors] == ["brunel"]


def test_loaded_cartridge_can_be_selected_through_engine(tmp_path):
    manifest = {
        "cartridges": [
            {"id": "atlas", "name": "Atlas", "system_prompt": "You are Atlas."}
        ]
    }
    path = _write(tmp_path, manifest)
    registry = load_cartridge_registry(path)

    assert registry.available_ids() == ("atlas",)
    assert registry.select("atlas").name == "Atlas"

    engine = ARCHEngine(registry=registry)
    engine.boot()
    assert engine.select_cartridge("ATLAS ").id == "atlas"


def test_loaded_defaults_affect_request_assembly(tmp_path):
    path = _write(tmp_path, _valid_manifest())
    engine = ARCHEngine(registry=load_cartridge_registry(path))
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.system_prompt.startswith("You are Brunel, an engineer of endurance.")
    assert "[State: Grounded Anchor]" in request.system_prompt
    assert request.temperature == 0.3
    assert request.max_tokens == 256


def test_explicit_arguments_override_loaded_defaults(tmp_path):
    path = _write(tmp_path, _valid_manifest())
    engine = ARCHEngine(registry=load_cartridge_registry(path))
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    request = engine.assemble_session_request(
        session.session_id, "Hello", temperature=0.9, max_tokens=64
    )

    assert request.temperature == 0.9
    assert request.max_tokens == 64


def test_missing_manifest_file_fails_safely(tmp_path):
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(tmp_path / "nope.json")


def test_invalid_json_fails_safely(tmp_path):
    path = _write(tmp_path, "{not valid json")
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_invalid_manifest_shape_fails_safely(tmp_path):
    path = _write(tmp_path, {"cartridges": {"id": "brunel"}})
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_unsupported_field_fails_safely(tmp_path):
    manifest = {"cartridges": [{"id": "x", "name": "X", "memory_network": True}]}
    path = _write(tmp_path, manifest)
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_missing_id_fails_safely(tmp_path):
    path = _write(tmp_path, {"cartridges": [{"name": "No Id"}]})
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_missing_name_fails_safely(tmp_path):
    path = _write(tmp_path, {"cartridges": [{"id": "no-name"}]})
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_invalid_descriptor_defaults_fail_safely(tmp_path):
    manifest = {
        "cartridges": [
            {"id": "bad", "name": "Bad", "default_max_tokens": -5}
        ]
    }
    path = _write(tmp_path, manifest)
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_duplicate_ids_fail_safely(tmp_path):
    manifest = {
        "cartridges": [
            {"id": "dup", "name": "One"},
            {"id": "DUP", "name": "Two"},
        ]
    }
    path = _write(tmp_path, manifest)
    with pytest.raises(CartridgeManifestError):
        load_cartridge_manifest(path)


def test_duplicate_ids_into_existing_registry_fail_safely(tmp_path):
    path = _write(tmp_path, {"cartridges": [{"id": "brunel", "name": "Brunel"}]})
    with pytest.raises(CartridgeManifestError):
        load_cartridge_registry(path, registry=default_cartridge_registry())


def test_mock_turn_remains_deterministic_with_loaded_cartridge(tmp_path):
    path = _write(tmp_path, _valid_manifest())
    engine = ARCHEngine(registry=load_cartridge_registry(path))
    engine.boot()
    session = engine.create_session(cartridge_id="brunel")

    provider = MockProvider(MockProviderConfig(echo_prompt=True))
    first = engine.run_session_turn(session.session_id, "Hello", provider)
    second = engine.run_session_turn(session.session_id, "Hello", provider)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
