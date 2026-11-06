"""The cartridges folder: Scribe boots from it and offers what's in it.

Plain words: put a cartridge entry in
``cartridges/cartridges.json``, restart, and it is on the
plate. Take it out, and it is gone. A broken manifest
fails the boot safely — Scribe never invents a persona
to cover a bad file. No Caveman cartridge is built here,
and no Psyrene cartridge either; this file only proves
the folder mechanism works, with a throwaway cartridge.
"""
import json
import os

import pytest

from scribe.archee_adapter import ArcheeEngine
from scribe.personas import plate, resolve_persona

REPO_ROOT = os.path.join(os.path.dirname(__file__), os.pardir)


def _write_manifest(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"cartridges": entries}), encoding="utf-8")


def _fake_manifest(tmp_path, entries):
    manifest = tmp_path / "cartridges" / "cartridges.json"
    _write_manifest(manifest, entries)
    return manifest


def test_temp_cartridge_boots_and_is_offered(tmp_path):
    manifest = _fake_manifest(tmp_path, [
        {"id": "testy", "name": "Testy", "active": True},
    ])
    engine = ArcheeEngine(tmp_path / "engines",
                          cartridge_manifest_path=manifest)
    try:
        assert engine.cartridges() == ("testy",)
        assert engine.cartridge_names() == {"testy": "Testy"}
        rows = {row["id"]: row for row in plate(engine)}
        # Brunel is not in this manifest, so the default
        # scribe voice is not offered either — no faking.
        assert set(rows) == {"testy", "build_your_own"}
        assert rows["testy"]["status"] == "available"
        assert rows["testy"]["name"] == "Testy"
        assert resolve_persona(engine, "testy") == "testy"
        # It can actually start a session.
        assert engine.new_session("testy")
    finally:
        engine.shutdown()


def test_removing_entry_removes_it_from_plate(tmp_path):
    manifest = _fake_manifest(tmp_path, [
        {"id": "testy", "name": "Testy", "active": True},
        {"id": "brunel", "name": "Brunel", "active": True},
    ])
    engine = ArcheeEngine(tmp_path / "engines",
                          cartridge_manifest_path=manifest)
    try:
        assert set(engine.cartridges()) == {"testy", "brunel"}
    finally:
        engine.shutdown()
    # Take testy out of the folder, boot again: it is gone.
    _write_manifest(manifest, [
        {"id": "brunel", "name": "Brunel", "active": True},
    ])
    engine2 = ArcheeEngine(tmp_path / "engines2",
                           cartridge_manifest_path=manifest)
    try:
        assert engine2.cartridges() == ("brunel",)
        rows = {row["id"]: row for row in plate(engine2)}
        assert set(rows) == {"scribe", "brunel", "build_your_own"}
        with pytest.raises(ValueError, match="unknown persona"):
            resolve_persona(engine2, "testy")
    finally:
        engine2.shutdown()


def test_inactive_entry_is_not_offered(tmp_path):
    manifest = _fake_manifest(tmp_path, [
        {"id": "testy", "name": "Testy", "active": False},
        {"id": "brunel", "name": "Brunel", "active": True},
    ])
    engine = ArcheeEngine(tmp_path / "engines",
                          cartridge_manifest_path=manifest)
    try:
        assert engine.cartridges() == ("brunel",)
        assert "testy" not in {r["id"] for r in plate(engine)}
    finally:
        engine.shutdown()


def test_malformed_manifest_fails_boot_safely(tmp_path):
    manifest = tmp_path / "cartridges" / "cartridges.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="manifest|not valid JSON"):
        ArcheeEngine(tmp_path / "engines",
                     cartridge_manifest_path=manifest)


def test_missing_manifest_fails_boot_safely(tmp_path):
    missing = tmp_path / "cartridges" / "cartridges.json"
    with pytest.raises(ValueError, match="manifest.*not found"):
        ArcheeEngine(tmp_path / "engines",
                     cartridge_manifest_path=missing)


def test_real_repo_manifest_offers_exactly_brunel(tmp_path):
    engine = ArcheeEngine(tmp_path / "engines")
    try:
        assert engine.cartridges() == ("brunel",)
        assert engine.cartridge_names() == {"brunel": "Brunel"}
        rows = plate(engine)
        assert [row["id"] for row in rows] == [
            "scribe", "brunel", "build_your_own"]
        assert resolve_persona(engine, "scribe") == "brunel"
        assert resolve_persona(engine, "brunel") == "brunel"
        with pytest.raises(ValueError, match="unknown persona"):
            resolve_persona(engine, "caveman")
        with pytest.raises(ValueError, match="unknown persona"):
            resolve_persona(engine, "psyrene")
    finally:
        engine.shutdown()


def test_manifest_path_resolves_from_repo_root_not_cwd(tmp_path, monkeypatch):
    # Starting Scribe from anywhere boots the same plate:
    # the manifest path comes from the module file, not cwd.
    monkeypatch.chdir(tmp_path)
    engine = ArcheeEngine(tmp_path / "engines")
    try:
        assert engine.cartridges() == ("brunel",)
        assert str(engine.manifest_path).endswith(
            os.path.join("cartridges", "cartridges.json"))
        assert os.path.isabs(engine.manifest_path)
    finally:
        engine.shutdown()
