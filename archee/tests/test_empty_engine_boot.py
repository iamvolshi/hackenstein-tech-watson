from backend.arche.ARCHEngine import ARCHEngine


def test_empty_engine_boots_without_cartridge():
    engine = ARCHEngine()

    status = engine.boot()
    status_snapshot = engine.get_status()
    runtime = engine.assemble_runtime()

    assert status.booted is True
    assert status.active_cartridge is None
    assert status_snapshot["booted"] is True
    assert status_snapshot["active_cartridge"] is None
    assert runtime["cartridge"] is None
    assert runtime["status"]["booted"] is True
    assert runtime["status"]["active_cartridge"] is None


def test_empty_engine_runtime_exposes_governance_and_pipeline():
    engine = ARCHEngine()
    engine.boot()

    runtime = engine.assemble_runtime()

    assert runtime["governance"]
    assert runtime["governance"]["constitution"]["active"] is True
    assert runtime["governance"]["constitution"]["articles"]
    assert runtime["pipeline"]
    assert "inbound" in runtime["pipeline"]
    assert "outbound" in runtime["pipeline"]


def test_brunel_identity_cartridge_loads_after_empty_boot():
    engine = ARCHEngine()
    engine.boot()

    cartridge = engine.load_cartridge("brunel")
    status_snapshot = engine.get_status()
    runtime = engine.assemble_runtime()

    assert cartridge.id == "brunel"
    assert status_snapshot["active_cartridge"] == "brunel"
    assert runtime["cartridge"]["id"] == "brunel"
    assert runtime["status"]["active_cartridge"] == "brunel"
