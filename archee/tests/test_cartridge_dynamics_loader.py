from dataclasses import dataclass

from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.cartridge_dynamics import DEFAULT_CHANNELS
from backend.arche.cartridge_dynamics_loader import (
    canonicalize_cartridge_id,
    load_cartridge_dynamics,
    load_cartridge_dynamics_from_descriptor,
    registered_dynamics_profile_ids,
)
from backend.arche.public_boot import create_public_boot_payload_from_engine


@dataclass(slots=True)
class DescriptorObject:
    cartridge_id: str | None = None
    dynamics_profile_id: str | None = None
    persona_id: str | None = None


def _without_created_ts(payload: dict) -> dict:
    return {key: value for key, value in payload.items() if key != "created_ts"}


def test_registered_dynamics_profile_ids_are_explicit():
    assert registered_dynamics_profile_ids() == (
        "brunel-commercial",
        "brunel-lab-rk",
        "psyrene-lab",
    )


def test_canonicalize_cartridge_id_handles_known_aliases():
    assert canonicalize_cartridge_id("BRUNEL") == "brunel-commercial"
    assert canonicalize_cartridge_id("rk") == "brunel-lab-rk"
    assert canonicalize_cartridge_id("psyrene") == "psyrene-lab"
    assert canonicalize_cartridge_id("  ") is None


def test_load_brunel_commercial_dynamics_profile():
    resolution = load_cartridge_dynamics("brunel-commercial")

    assert resolution.fallback_used is False
    assert resolution.source == "registered_profile"
    assert resolution.resolved_cartridge_id == "brunel-commercial"
    assert resolution.profile.label == "BRUNEL Commercial"
    assert resolution.profile.expression_permissions.business_safe is True
    assert resolution.profile.channel_dynamics["self_reference"].ceiling <= 0.35


def test_load_brunel_lab_rk_dynamics_profile_from_alias():
    resolution = load_cartridge_dynamics("rk")

    assert resolution.fallback_used is False
    assert resolution.resolved_cartridge_id == "brunel-lab-rk"
    assert resolution.profile.expression_permissions.sparring_partner is True
    assert resolution.profile.channel_dynamics["relational"].ceiling >= 0.9


def test_load_psyrene_dynamics_profile():
    resolution = load_cartridge_dynamics("psyrene")

    assert resolution.fallback_used is False
    assert resolution.resolved_cartridge_id == "psyrene-lab"
    assert resolution.profile.expression_permissions.sentience_language is True
    assert resolution.profile.channel_dynamics["affect"].sends.expression >= 0.9


def test_unknown_cartridge_gets_neutral_fallback():
    resolution = load_cartridge_dynamics("unknown-persona")

    assert resolution.fallback_used is True
    assert resolution.source == "neutral_fallback"
    assert resolution.resolved_cartridge_id == "unknown-persona"
    assert tuple(resolution.profile.channel_dynamics.keys()) == DEFAULT_CHANNELS
    assert resolution.profile.channel_dynamics["perception"].threshold == 0.5
    assert resolution.profile.channel_dynamics["perception"].sends.expression == 0.0


def test_missing_cartridge_gets_neutral_fallback():
    resolution = load_cartridge_dynamics(None)

    assert resolution.fallback_used is True
    assert resolution.resolved_cartridge_id == "neutral"
    assert tuple(resolution.profile.channel_dynamics.keys()) == DEFAULT_CHANNELS


def test_loader_reads_explicit_descriptor_mapping_without_inference():
    descriptor = {
        "persona_id": "brunel",
        "voice": "romantic engineer",
        "personality_text": "make this hotter",
    }

    resolution = load_cartridge_dynamics_from_descriptor(descriptor)

    assert resolution.fallback_used is False
    assert resolution.resolved_cartridge_id == "brunel-commercial"
    assert resolution.metadata["descriptor_field"] == "persona_id"


def test_loader_prefers_explicit_dynamics_profile_id_over_persona_id():
    descriptor = {
        "persona_id": "brunel",
        "dynamics_profile_id": "brunel-lab-rk",
    }

    resolution = load_cartridge_dynamics_from_descriptor(descriptor)

    assert resolution.fallback_used is False
    assert resolution.resolved_cartridge_id == "brunel-lab-rk"
    assert resolution.metadata["descriptor_field"] == "dynamics_profile_id"


def test_loader_reads_descriptor_object():
    descriptor = DescriptorObject(cartridge_id="psyrene")

    resolution = load_cartridge_dynamics_from_descriptor(descriptor)

    assert resolution.fallback_used is False
    assert resolution.resolved_cartridge_id == "psyrene-lab"
    assert resolution.metadata["descriptor_field"] == "cartridge_id"


def test_loader_without_descriptor_id_uses_neutral_fallback():
    descriptor = {"voice": "unknown", "personality_text": "do not infer dynamics from this"}

    resolution = load_cartridge_dynamics_from_descriptor(descriptor)

    assert resolution.fallback_used is True
    assert resolution.resolved_cartridge_id == "neutral"
    assert resolution.metadata["descriptor_field"] is None


def test_loader_does_not_affect_public_boot_payload():
    engine = ARCHEngine()
    engine.boot()

    before = create_public_boot_payload_from_engine(engine).as_dict()
    resolution = load_cartridge_dynamics("brunel-lab-rk")
    after = create_public_boot_payload_from_engine(engine).as_dict()

    assert resolution.resolved_cartridge_id == "brunel-lab-rk"
    assert _without_created_ts(before) == _without_created_ts(after)
    assert before["active_cartridge"] is None
    assert before["requires_persona_selection"] is True
    assert before["chat_enabled"] is False
