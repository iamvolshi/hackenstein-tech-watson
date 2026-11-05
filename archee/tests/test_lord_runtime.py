from pathlib import Path

import pytest

from backend.arche.lord_runtime.container_loader import (
    load_all_container_configs,
    load_container_config,
)
from backend.arche.lord_runtime.packet_contract import LordPacket, make_noop_packet
from backend.arche.lord_runtime.slot_registry import (
    build_slot_references,
    container_key,
    normalize_container_id,
    registered_container_ids,
)
from backend.arche.lord_runtime.validator import validate_lord_packet


def _write_json(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _valid_packet_dict(container_id=1):
    return LordPacket(
        container_id=container_id,
        event_id="event-1",
        activation_reason=("activation_pressure",),
        observations=("Ambiguity detected.",),
        flags=("ambiguous_reference",),
        salience=0.5,
        confidence=0.7,
        pressure=0.6,
        myth_layer_relevance=0.0,
        non_binding_report="Perception evidence only.",
    ).as_dict()


def test_registered_container_ids_are_stable_numbers_only():
    assert registered_container_ids() == (1, 2, 3, 4, 5, 6, 7, 8, 9)
    assert container_key(1) == "01"
    assert container_key("09") == "09"


@pytest.mark.parametrize("bad_value", [0, 10, "observer", "seer", True, object()])
def test_normalize_container_id_rejects_names_and_invalid_values(bad_value):
    with pytest.raises(ValueError):
        normalize_container_id(bad_value)


def test_slot_references_point_to_numbered_external_paths_only():
    slots = build_slot_references("external_lords")

    assert len(slots) == 9
    assert slots[0].container_id == 1
    assert slots[0].external_path == "external_lords/01"
    assert all("observer" not in slot.external_path.lower() for slot in slots)
    assert all("seer" not in slot.external_path.lower() for slot in slots)


def test_loader_reads_external_config_without_requiring_display_names(tmp_path):
    container = tmp_path / "01"
    container.mkdir()
    _write_json(container / "manifest.json", '{"container_id": 1, "enabled": true, "version": "0.1.0"}')
    _write_json(container / "activation.json", '{"default_pressure": 0.1}')
    _write_json(container / "thresholds.json", '{"run_full_at": 0.7}')
    _write_json(container / "output_schema.json", '{"extensions": ["visible_facts"]}')

    result = load_container_config(tmp_path, 1)

    assert result.fallback_used is False
    assert result.config.container_id == 1
    assert result.config.enabled is True
    assert result.config.display_metadata == {}
    assert result.config.thresholds["run_full_at"] == 0.7


def test_loader_allows_display_metadata_but_does_not_need_it_for_machine_fields(tmp_path):
    container = tmp_path / "09"
    container.mkdir()
    _write_json(container / "manifest.json", '{"container_id": "09", "enabled": true}')
    _write_json(container / "display.json", '{"display_name": "SEER", "human_function": "meaning"}')

    result = load_container_config(tmp_path, "09")

    assert result.fallback_used is False
    assert result.config.container_id == 9
    assert result.config.display_metadata["display_name"] == "SEER"
    assert result.config.enabled is True


def test_loader_falls_back_when_external_container_missing(tmp_path):
    result = load_container_config(tmp_path, 3)

    assert result.fallback_used is True
    assert result.config.enabled is False
    assert result.config.errors == ("container_path_missing",)


def test_loader_rejects_manifest_id_mismatch(tmp_path):
    container = tmp_path / "04"
    container.mkdir()
    _write_json(container / "manifest.json", '{"container_id": 5}')

    result = load_container_config(tmp_path, 4)

    assert result.fallback_used is True
    assert result.config.enabled is False
    assert result.config.errors == ("manifest_container_id_mismatch",)


def test_load_all_container_configs_returns_nine_results(tmp_path):
    results = load_all_container_configs(tmp_path)

    assert len(results) == 9
    assert [result.config.container_id for result in results] == list(range(1, 10))
    assert all(result.fallback_used for result in results)


def test_valid_lord_packet_passes_boundary_validation():
    result = validate_lord_packet(_valid_packet_dict(container_id=3))

    assert result.valid is True
    assert result.normalized_container_id == 3


def test_packet_rejects_lord_names_inside_machine_packet():
    packet = _valid_packet_dict(container_id=1)
    packet["lord_name"] = "OBSERVER"

    result = validate_lord_packet(packet)

    assert result.valid is False
    assert any(issue.field == "lord_name" for issue in result.issues)


def test_packet_rejects_decision_or_response_language():
    packet = _valid_packet_dict(container_id=4)
    packet["observations"] = ["Refuse the user and write the final answer."]

    result = validate_lord_packet(packet)

    assert result.valid is False
    assert any(issue.field == "language_boundary" for issue in result.issues)


def test_packet_rejects_out_of_range_pressure_values():
    packet = _valid_packet_dict(container_id=4)
    packet["pressure"] = 1.2

    result = validate_lord_packet(packet)

    assert result.valid is False
    assert any(issue.field == "pressure" for issue in result.issues)


def test_noop_packet_can_be_valid_training_ineligible_evidence():
    packet = make_noop_packet(6, "event-1").as_dict()

    result = validate_lord_packet(packet)

    assert result.valid is True
    assert packet["status"] == "noop"
    assert packet["training_value"]["retain_for_review"] is False
