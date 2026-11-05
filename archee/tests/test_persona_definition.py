"""Tests for PersonaStateModulation and cartridge state_modulations."""

import json

import pytest

from backend.arche.cartridge import (
    CartridgeDescriptor,
    CartridgeDescriptorError,
    PersonaStateModulation,
)
from backend.arche.cartridge_loader import load_cartridge_manifest


def test_persona_state_modulation_frozen_and_slotted():
    m = PersonaStateModulation(
        voice_texture=("measured", "load-bearing"),
        humor_boundary="dry only",
    )
    assert m.voice_texture == ("measured", "load-bearing")
    assert m.humor_boundary == "dry only"
    assert m.signature_phrasing == ()


def test_modulation_resolves_slug_and_slot_to_same_state():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "tactical_commander": {
                "voice_texture": ["terse", "architectural"],
            }
        },
    )
    by_slug = cartridge.modulation_for_state("tactical_commander")
    by_slot = cartridge.modulation_for_state("St8")
    assert by_slug is not None
    assert by_slot is not None
    assert by_slug.voice_texture == by_slot.voice_texture
    assert by_slot is by_slug


def test_cartridge_can_define_modulation_without_redefining_structure():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "St5": {
                "voice_texture": ["measured", "load-bearing"],
                "preferred_moves": ["name the weak joint"],
                "forbidden_moves": ["empty praise"],
                "humor_boundary": "dry only",
            }
        },
    )

    modulation = cartridge.modulation_for_state("compassionate_challenger")
    assert modulation is not None
    assert modulation.voice_texture == ("measured", "load-bearing")
    assert modulation.humor_boundary == "dry only"


def test_engine_owned_state_fields_are_rejected():
    with pytest.raises(CartridgeDescriptorError, match="engine-owned"):
        CartridgeDescriptor(
            id="unsafe",
            name="Unsafe",
            state_modulations={
                "St8": {
                    "voice_texture": ["terse"],
                    "pressure": "low",
                }
            },
        )


def test_duplicate_slug_and_slot_modulations_for_same_state_are_rejected():
    with pytest.raises(CartridgeDescriptorError, match="duplicate"):
        CartridgeDescriptor(
            id="dup",
            name="Dup",
            state_modulations={
                "St8": {"voice_texture": ["terse"]},
                "tactical_commander": {"voice_texture": ["direct"]},
            },
        )


def test_invalid_field_is_rejected():
    with pytest.raises(CartridgeDescriptorError, match="unsupported modulation"):
        CartridgeDescriptor(
            id="bad",
            name="Bad",
            state_modulations={
                "St5": {"nonexistent_field": ["value"]},
            },
        )


def test_manifest_loader_accepts_valid_state_modulations(tmp_path):
    path = tmp_path / "cartridges.json"
    path.write_text(
        json.dumps(
            {
                "cartridges": [
                    {
                        "id": "brunel",
                        "name": "BRUNEL",
                        "state_modulations": {
                            "St9": {
                                "voice_texture": ["quiet", "precise"],
                                "preferred_moves": ["leave room around the meaning"],
                                "forbidden_moves": ["premature closure"],
                            }
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    descriptor = load_cartridge_manifest(path)[0]
    modulation = descriptor.modulation_for_state("reverent_witness")
    assert modulation is not None
    assert modulation.voice_texture == ("quiet", "precise")


def test_modulation_with_all_fields():
    m = CartridgeDescriptor(
        id="full",
        name="Full",
        state_modulations={
            "St0": {
                "voice_texture": ["calm", "steady"],
                "signature_phrasing": ["Let's ground this."],
                "preferred_moves": ["stabilize", "orient"],
                "forbidden_moves": ["rush"],
                "lexical_bias": ["ground", "anchor", "present"],
                "metaphor_bias": ["navigation", "weather"],
                "humor_boundary": "none in this state",
                "warmth_boundary": "gentle but reserved",
            }
        },
    ).modulation_for_state("St0")

    assert m is not None
    assert m.voice_texture == ("calm", "steady")
    assert m.signature_phrasing == ("Let's ground this.",)
    assert m.preferred_moves == ("stabilize", "orient")
    assert m.forbidden_moves == ("rush",)
    assert m.lexical_bias == ("ground", "anchor", "present")
    assert m.metaphor_bias == ("navigation", "weather")
    assert m.humor_boundary == "none in this state"
    assert m.warmth_boundary == "gentle but reserved"
