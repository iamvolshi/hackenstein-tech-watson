"""Tests for optional ARCHEngine boot from a local cartridge manifest path.

Covers: default boot unchanged, manifest boot populating the engine-owned
registry through the existing loader/selection boundary, loaded defaults driving
request assembly (explicit args still win), safe boot failures, boot idempotency,
and MockProvider determinism.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge_loader import CartridgeManifestError
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


def _write(tmp_path: Path, document) -> Path:
    path = tmp_path / "manifest.json"
    if isinstance(document, str):
        path.write_text(document, encoding="utf-8")
    else:
        path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _manifest() -> dict:
    return {
        "cartridges": [
            {
                "id": "atlas",
                "name": "Atlas",
                "system_prompt": "You are Atlas.",
                "default_temperature": 0.3,
                "default_max_tokens": 256,
            }
        ]
    }


def test_default_boot_still_exposes_brunel():
    engine = ARCHEngine()
    engine.boot()
    assert "brunel" in engine.available_cartridges()


def test_boot_from_manifest_exposes_loaded_cartridge(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()

    assert engine.available_cartridges() == ("atlas",)
    # Manifest boot replaces the code-seeded default rather than adding to it.
    assert "brunel" not in engine.available_cartridges()
    assert engine.select_cartridge("atlas").name == "Atlas"


def test_loaded_manifest_cartridge_can_create_session(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()

    session = engine.create_session(cartridge_id="atlas")
    assert session.cartridge_id == "atlas"


def test_loaded_manifest_defaults_affect_request_assembly(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()
    session = engine.create_session(cartridge_id="atlas")

    request = engine.assemble_session_request(session.session_id, "Hello")

    assert request.system_prompt.startswith("You are Atlas.")
    assert request.temperature == 0.3
    assert request.max_tokens == 256


def test_explicit_args_override_loaded_manifest_defaults(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()
    session = engine.create_session(cartridge_id="atlas")

    request = engine.assemble_session_request(
        session.session_id, "Hello", temperature=0.9, max_tokens=64
    )

    assert request.temperature == 0.9
    assert request.max_tokens == 64


def test_manifest_boot_missing_file_fails_safely(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=tmp_path / "nope.json")
    with pytest.raises(CartridgeManifestError):
        engine.boot()
    # A failed manifest boot leaves the engine unbooted.
    assert engine.booted is False


def test_manifest_boot_invalid_shape_fails_safely(tmp_path):
    path = _write(tmp_path, {"cartridges": {"id": "atlas"}})
    engine = ARCHEngine(cartridge_manifest_path=path)
    with pytest.raises(CartridgeManifestError):
        engine.boot()


def test_explicit_registry_takes_precedence_over_manifest_path(tmp_path):
    from backend.arche.cartridge_registry import default_cartridge_registry

    engine = ARCHEngine(
        registry=default_cartridge_registry(),
        cartridge_manifest_path=_write(tmp_path, _manifest()),
    )
    engine.boot()
    # Explicit registry wins; the manifest is not loaded over it.
    assert "brunel" in engine.available_cartridges()
    assert "atlas" not in engine.available_cartridges()


def test_repeated_boot_does_not_reload_manifest(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()
    # Idempotent boot: a second boot must not re-register and raise duplicates.
    engine.boot()
    assert engine.available_cartridges() == ("atlas",)


def test_manifest_boot_uses_same_selection_boundary(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()
    # Selection goes through the same registry the loader populated.
    assert engine.select_cartridge("atlas") is engine.registry.select("atlas")


def test_mock_turn_remains_deterministic_after_manifest_boot(tmp_path):
    engine = ARCHEngine(cartridge_manifest_path=_write(tmp_path, _manifest()))
    engine.boot()
    session = engine.create_session(cartridge_id="atlas")

    provider = MockProvider(MockProviderConfig(echo_prompt=True))
    first = engine.run_session_turn(session.session_id, "Hello", provider)
    second = engine.run_session_turn(session.session_id, "Hello", provider)

    assert first.metadata["no_api_call"] is True
    assert first.content == second.content
