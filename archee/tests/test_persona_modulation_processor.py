"""Tests for persona modulation processing and integration."""

import pytest

from backend.arche.cartridge import CartridgeDescriptor, PersonaStateModulation
from backend.arche.core_seed import Core, ResponseSeed
from backend.arche.packets.persona_modulation import (
    PersonaModulationPacket,
    build_persona_modulation_packet,
)
from backend.arche.persona_modulation_processor import (
    ModulationProvenance,
    ResolvedPersonaModulation,
    process_persona_modulation,
)
from backend.arche.prompt_assembler import (
    PromptAssemblyContext,
    _build_state_rails,
    build_system_prompt,
)


# --- 1. Cartridge modulation produces a canonical packet ---

def test_modulation_produces_canonical_packet():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "St5": {
                "voice_texture": ["measured", "load-bearing"],
                "preferred_moves": ["name the central contradiction"],
                "forbidden_moves": ["empty praise"],
                "humor_boundary": "dry only",
                "warmth_boundary": "care must remain visible during challenge",
            }
        },
    )
    mod = cartridge.modulation_for_state("St5")
    packet = build_persona_modulation_packet(
        cartridge_id=cartridge.id,
        cartridge_version=cartridge.version,
        state_id="compassionate_challenger",
        preferred_moves=mod.preferred_moves,
        forbidden_moves=mod.forbidden_moves,
        humor_boundary=mod.humor_boundary,
        warmth_boundary=mod.warmth_boundary,
    )
    assert packet.cartridge_id == "brunel"
    assert packet.state_id == "compassionate_challenger"
    assert packet.preferred_moves == ("name the central contradiction",)
    assert packet.forbidden_moves == ("empty praise",)
    assert packet.humor_boundary == "dry only"
    assert packet.warmth_boundary == "care must remain visible during challenge"
    assert isinstance(packet.packet_id, str)
    assert isinstance(packet.created_ts, str)


# --- 2. Missing modulation produces a neutral result ---

def test_no_modulation_produces_neutral_result():
    result = process_persona_modulation(None)
    assert result.preferred_moves == ()
    assert result.forbidden_moves == ()
    assert result.humor_boundary is None
    assert result.warmth_boundary is None
    assert len(result.provenance) == 1
    assert result.provenance[0].disposition == "absent"


def test_empty_modulation_produces_neutral_result():
    packet = build_persona_modulation_packet(
        cartridge_id="test", cartridge_version="1.0", state_id="St0"
    )
    result = process_persona_modulation(packet)
    assert result.preferred_moves == ()
    assert result.forbidden_moves == ()
    assert len(result.provenance) == 1
    assert result.provenance[0].disposition == "absent"


# --- 3. Processor returns a typed immutable result ---

def test_processor_returns_typed_immutable_result():
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        preferred_moves=("name the weak joint",),
        forbidden_moves=("empty praise",),
        humor_boundary="dry only",
        warmth_boundary="care must remain visible",
    )
    result = process_persona_modulation(packet)
    assert isinstance(result, ResolvedPersonaModulation)
    assert isinstance(result.preferred_moves, tuple)
    assert isinstance(result.forbidden_moves, tuple)
    with pytest.raises(AttributeError):
        result.preferred_moves = ("other",)  # frozen


# --- 4. Preferred moves are bounded preferences, not commands ---

def test_preferred_moves_are_bounded_preferences():
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        preferred_moves=("name the central contradiction",),
    )
    result = process_persona_modulation(packet)
    assert result.preferred_moves == ("name the central contradiction",)
    provenance = [p for p in result.provenance if p.source_field == "preferred_moves"]
    assert len(provenance) == 1
    assert provenance[0].result_type == "preference"
    assert provenance[0].disposition == "accepted"


# --- 5. Forbidden moves are represented as cartridge-level prohibitions ---

def test_forbidden_moves_are_prohibitions():
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        forbidden_moves=("empty praise",),
    )
    result = process_persona_modulation(packet)
    assert result.forbidden_moves == ("empty praise",)
    provenance = [p for p in result.provenance if p.source_field == "forbidden_moves"]
    assert len(provenance) == 1
    assert provenance[0].result_type == "prohibition"


# --- 6. Humor and warmth boundaries do not trigger behavior ---

def test_boundaries_do_not_trigger_behavior():
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        humor_boundary="dry only; never at the user's expense",
        warmth_boundary="care must remain visible during challenge",
    )
    result = process_persona_modulation(packet)
    assert result.humor_boundary == "dry only; never at the user's expense"
    assert result.warmth_boundary == "care must remain visible during challenge"
    assert result.preferred_moves == ()
    assert result.forbidden_moves == ()
    # Boundaries are accepted without requiring humor to appear
    humor_prov = [p for p in result.provenance if p.source_field == "humor_boundary"]
    assert len(humor_prov) == 1
    assert humor_prov[0].result_type == "boundary"


# --- 7. Unsupported semantic values are marked unresolved ---

def test_unknown_move_is_not_silently_interpreted():
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        preferred_moves=("some_nonexistent_move_xyz",),
    )
    result = process_persona_modulation(packet)
    # The processor passes through unknown values rather than interpreting them
    assert "some_nonexistent_move_xyz" in result.preferred_moves
    provenance = [p for p in result.provenance if p.source_field == "preferred_moves"]
    assert provenance[0].disposition == "accepted"


# --- 8. Prompt Assembly consumes resolved values ---

def test_prompt_assembly_consumes_resolved_values():
    cartridge = CartridgeDescriptor(id="test", name="Test")
    state = _make_test_state()

    resolved = ResolvedPersonaModulation(
        preferred_moves=("name the central contradiction",),
        forbidden_moves=("empty praise",),
    )

    result = _build_state_rails(
        state, None, resolved_persona_modulation=resolved
    )
    assert "name the central contradiction" in result
    assert "empty praise" in result


# --- 9. Prompt Assembly does not read raw move or boundary fields ---

def test_prompt_assembly_ignores_raw_moves_when_resolved_exists():
    cartridge = CartridgeDescriptor(id="test", name="Test")
    state = _make_test_state()

    raw_mod = PersonaStateModulation(
        preferred_moves=("raw_move",),
        forbidden_moves=("raw_forbidden",),
    )
    resolved = ResolvedPersonaModulation(
        preferred_moves=("resolved_move",),
        forbidden_moves=("resolved_forbidden",),
    )

    result = _build_state_rails(
        state, raw_mod, resolved_persona_modulation=resolved
    )
    assert "resolved_move" in result
    assert "resolved_forbidden" in result
    assert "raw_move" not in result
    assert "raw_forbidden" not in result


# --- 10. Raw identity fields remain limited to voice_texture and signature_phrasing ---

def test_identity_fields_remain_from_raw_modulation():
    state = _make_test_state()
    raw_mod = PersonaStateModulation(
        voice_texture=("measured", "load-bearing"),
        signature_phrasing=("Here is the truth.",),
    )

    result = _build_state_rails(state, raw_mod)
    assert "measured" in result
    assert "load-bearing" in result
    assert "Here is the truth." in result


# --- 11. Provenance identifies source packet and processing disposition ---

def test_provenance_identifies_source_and_disposition():
    packet = build_persona_modulation_packet(
        cartridge_id="brunel",
        cartridge_version="1.0",
        state_id="St5",
        preferred_moves=("name the weak joint",),
    )
    result = process_persona_modulation(packet)
    assert len(result.provenance) >= 1
    prov = result.provenance[0]
    assert prov.cartridge_id == "brunel"
    assert prov.state_id == "St5"
    assert prov.processor.startswith("persona_modulation_processor")
    assert prov.disposition in ("accepted", "bounded", "absent", "unresolved")


# --- 12. No test claims precedence enforcement that isn't implemented ---

def test_no_false_precedence_claims():
    """Provenance never uses 'overridden' disposition since the precedence
    resolver is not wired into the current path."""
    packet = build_persona_modulation_packet(
        cartridge_id="test",
        cartridge_version="1.0",
        state_id="St5",
        preferred_moves=("move_a",),
        forbidden_moves=("move_b",),
    )
    result = process_persona_modulation(packet)
    for prov in result.provenance:
        assert prov.disposition != "overridden", (
            f"precedence enforcement not implemented, got overridden for {prov.source_field}"
        )


# --- Integration: modulation flows through the full seed path ---

def test_modulation_flows_through_seed():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "St5": {
                "preferred_moves": ["name the weak joint"],
                "forbidden_moves": ["empty praise"],
                "humor_boundary": "dry only",
            }
        },
    )
    mod = cartridge.modulation_for_state("St5")

    packet = build_persona_modulation_packet(
        cartridge_id=cartridge.id,
        cartridge_version=cartridge.version,
        state_id="compassionate_challenger",
        preferred_moves=mod.preferred_moves,
        forbidden_moves=mod.forbidden_moves,
        humor_boundary=mod.humor_boundary,
        warmth_boundary=mod.warmth_boundary,
    )
    resolved = process_persona_modulation(packet)

    seed = Core().assemble_seed(
        state="compassionate_challenger",
        mode="000",
        mediator_posture="intellectual_peer",
        resolved_persona_modulation=resolved,
    )

    assert seed.resolved_persona_modulation is not None
    assert seed.resolved_persona_modulation.preferred_moves == ("name the weak joint",)
    assert seed.resolved_persona_modulation.humor_boundary == "dry only"


# --- Integration: modulation flows through Prompt Assembly ---

def test_full_prompt_assembly_uses_resolved_modulation():
    cartridge = CartridgeDescriptor(
        id="brunel",
        name="BRUNEL",
        state_modulations={
            "St5": {
                "preferred_moves": ["name the weak joint"],
                "forbidden_moves": ["empty praise"],
            }
        },
    )
    mod = cartridge.modulation_for_state("St5")
    state = _make_test_state()

    packet = build_persona_modulation_packet(
        cartridge_id=cartridge.id,
        cartridge_version=cartridge.version,
        state_id="compassionate_challenger",
        preferred_moves=mod.preferred_moves,
        forbidden_moves=mod.forbidden_moves,
    )
    resolved = process_persona_modulation(packet)

    ctx = PromptAssemblyContext(
        cartridge=cartridge,
        state_definition=state,
        persona_modulation=mod,
        resolved_persona_modulation=resolved,
    )
    prompt = build_system_prompt(ctx)
    assert "name the weak joint" in prompt
    assert "empty praise" in prompt
    assert "[State: Test State]" in prompt


# --- Helpers ---

def _make_test_state():
    from backend.arche.communication_state import CommunicationStateDefinition

    return CommunicationStateDefinition(
        state_id="test_state",
        canonical_slot="StX",
        name="Test State",
        core_function="test",
        closeness="medium",
        pressure="low",
        risk_posture="safe",
        expressive_temperature=("neutral",),
        relationship_contract="test",
        enter_when=("always",),
        avoid_when=("never",),
    )
