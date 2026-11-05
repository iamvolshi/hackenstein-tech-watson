"""Tests for Assignment 014: Deterministic Modulation Rendering and Replay Integrity.

Verifies:
  - Canonical modulation rendering and ordering
  - Structured runtime provenance (PersonaModulationTrace)
  - Defensive snapshot isolation
  - Serialization contracts (JSON-compatible, round-trip)
  - Fingerprint coverage (SHA-256 deterministic fingerprinting)
  - Replay determinism
  - Authority boundary enforcement
"""

import copy
import json
import pytest

from backend.arche import (
    PersonaModulationTrace,
    build_persona_modulation_trace,
    render_persona_state_modulation,
)
from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.enhanced_turn_runner import run_enhanced_turn
from backend.arche.cartridge import (
    CartridgeDescriptor,
    PersonaStateModulation,
)
from backend.arche.chimera_compatibility import (
    cartridge_descriptor_from_chimera_payload,
    register_chimera_payload,
)
from backend.arche.cognitive_replay import (
    CognitiveReplayInput,
    replay_cognitive_front_half,
)
from backend.arche.cognitive_snapshot import (
    CognitiveSnapshot,
    PersonaModulationSnapshot,
    cognitive_snapshot_fingerprint,
)
from backend.arche.communication_state import get_communication_state
from backend.arche.persona_communication_packet import (
    build_persona_communication_packet,
)
from backend.arche.persona_modulation_processor import (
    ResolvedPersonaModulation,
    process_persona_modulation,
)
from backend.arche.prompt_assembler import (
    PromptAssemblyContext,
    build_system_prompt,
)
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig


# ══════════════════════════════════════════════════════════════════════
# 1. Canonical Rendering
# ══════════════════════════════════════════════════════════════════════


def test_render_all_eight_fields_in_fixed_order():
    mod = PersonaStateModulation(
        voice_texture=("crisp", "composed"),
        signature_phrasing=("Look closer.", "Notice the pattern."),
        preferred_moves=("verify assumptions", "state facts"),
        forbidden_moves=("speculate wildly",),
        lexical_bias=("analytical", "precise"),
        metaphor_bias=("architectural", "mechanical"),
        humor_boundary="subtle, dry",
        warmth_boundary="measured, polite",
    )

    rendered = render_persona_state_modulation("grounded_anchor", mod)

    assert "[Persona State Modulation: Grounded Anchor]" in rendered

    lines = rendered.splitlines()
    assert lines[0] == "[Persona State Modulation: Grounded Anchor]"
    assert lines[1] == "Voice Texture: crisp, composed"
    assert lines[2] == "Signature Phrasing: Look closer., Notice the pattern."
    assert lines[3] == "Preferred Moves: verify assumptions, state facts"
    assert lines[4] == "Forbidden Moves: speculate wildly"
    assert lines[5] == "Lexical Bias: analytical, precise"
    assert lines[6] == "Metaphor Bias: architectural, mechanical"
    assert lines[7] == "Humor Boundary: subtle, dry"
    assert lines[8] == "Warmth Boundary: measured, polite"


def test_render_omits_missing_and_empty_fields():
    mod = PersonaStateModulation(
        voice_texture=("calm",),
        humor_boundary="dry",
    )

    rendered = render_persona_state_modulation("grounded_anchor", mod)

    assert "Voice Texture: calm" in rendered
    assert "Humor Boundary: dry" in rendered
    assert "Signature Phrasing" not in rendered
    assert "Preferred Moves" not in rendered
    assert "Forbidden Moves" not in rendered
    assert "Warmth Boundary" not in rendered


def test_render_returns_empty_string_when_no_fields_present():
    empty_mod = PersonaStateModulation()
    assert render_persona_state_modulation("grounded_anchor", empty_mod) == ""
    assert render_persona_state_modulation("grounded_anchor", None) == ""


def test_render_dict_insertion_order_independence():
    payload1 = {
        "voice_texture": ["calm"],
        "signature_phrasing": ["yes"],
        "preferred_moves": ["move1"],
        "forbidden_moves": ["move2"],
        "lexical_bias": ["lex"],
        "metaphor_bias": ["meta"],
        "humor_boundary": "dry",
        "warmth_boundary": "warm",
    }
    payload2 = {
        "warmth_boundary": "warm",
        "humor_boundary": "dry",
        "metaphor_bias": ["meta"],
        "lexical_bias": ["lex"],
        "forbidden_moves": ["move2"],
        "preferred_moves": ["move1"],
        "signature_phrasing": ["yes"],
        "voice_texture": ["calm"],
    }

    mod1 = PersonaStateModulation.from_dict(payload1)
    mod2 = PersonaStateModulation.from_dict(payload2)

    r1 = render_persona_state_modulation("grounded_anchor", mod1)
    r2 = render_persona_state_modulation("grounded_anchor", mod2)

    assert r1 == r2


def test_prompt_assembly_ordering_and_single_block():
    desc = CartridgeDescriptor(
        id="test-cart",
        system_prompt="Primary System Prompt Instructions.",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(
                voice_texture=("steady",),
            )
        },
    )
    state_def = get_communication_state("grounded_anchor")
    mod = desc.modulation_for_state("grounded_anchor")

    ctx = PromptAssemblyContext(
        cartridge=desc,
        state_definition=state_def,
        persona_modulation=mod,
        mode_id="000",
    )

    prompt = build_system_prompt(ctx)

    pos_sys = prompt.find("Primary System Prompt Instructions.")
    pos_rail = prompt.find("[State: Grounded Anchor]")
    pos_mod = prompt.find("[Persona State Modulation: Grounded Anchor]")
    pos_mode = prompt.find("Operating mode: 000")

    assert pos_sys != -1
    assert pos_rail != -1
    assert pos_mod != -1
    assert pos_mode != -1

    assert pos_sys < pos_rail < pos_mod < pos_mode
    assert prompt.count("[Persona State Modulation: Grounded Anchor]") == 1


# ══════════════════════════════════════════════════════════════════════
# 2. Trace and Provenance
# ══════════════════════════════════════════════════════════════════════


def test_persona_modulation_trace_contents():
    desc = CartridgeDescriptor(
        id="cart-trace-test",
        version="1.2.3",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(
                voice_texture=("clear",),
                signature_phrasing=("Observe.",),
            )
        },
    )
    mod = desc.modulation_for_state("grounded_anchor")

    trace = build_persona_modulation_trace(
        cartridge=desc,
        state_id="grounded_anchor",
        modulation=mod,
    )

    assert trace.cartridge_id == "cart-trace-test"
    assert trace.cartridge_version == "1.2.3"
    assert trace.selected_state_id == "grounded_anchor"
    assert trace.has_modulation is True
    assert trace.normalized_modulation["voice_texture"] == ("clear",)
    assert "Voice Texture: clear" in trace.rendered_text

    d = trace.as_dict()
    assert d["cartridge_id"] == "cart-trace-test"
    assert d["selected_state_id"] == "grounded_anchor"
    assert json.dumps(d)


def test_persona_modulation_trace_excludes_governance_authority():
    desc = CartridgeDescriptor(id="cart-trace-clean")
    trace = build_persona_modulation_trace(
        cartridge=desc,
        state_id="grounded_anchor",
        modulation=None,
    )
    d = trace.as_dict()

    forbidden_keys = {"verdict", "tribunal", "governance", "pressure", "policy"}
    assert not (set(d.keys()) & forbidden_keys)


# ══════════════════════════════════════════════════════════════════════
# 3. Isolation
# ══════════════════════════════════════════════════════════════════════


def test_source_payload_mutation_isolation():
    raw_payload = {
        "id": "mutation-test",
        "name": "Mutation Test",
        "version": "1.0",
        "active": True,
        "metadata": {
            "chimera": {
                "source_projection_id": "proj-123",
                "translated_at": "2026-03-31T12:00:00Z",
                "translator_version": "0.1.0",
            }
        },
        "state_modulations": {
            "grounded_anchor": {
                "voice_texture": ["original_voice"],
                "signature_phrasing": ["original_phrase"],
            }
        },
    }

    desc = cartridge_descriptor_from_chimera_payload(raw_payload)

    # Mutate source payload after creation
    raw_payload["state_modulations"]["grounded_anchor"]["voice_texture"].append("corrupted")
    raw_payload["id"] = "corrupted-id"

    mod = desc.modulation_for_state("grounded_anchor")
    assert desc.id == "mutation-test"
    assert mod.voice_texture == ("original_voice",)


def test_serialized_output_mutation_isolation():
    desc = CartridgeDescriptor(
        id="ser-test",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(voice_texture=("v1",))
        },
    )

    serialized = desc.as_dict()
    serialized["state_modulations"]["grounded_anchor"]["voice_texture"] = ("mutated",)

    # Descriptor state remains unchanged
    mod = desc.modulation_for_state("grounded_anchor")
    assert mod.voice_texture == ("v1",)


def test_session_activity_does_not_mutate_cartridge_modulation():
    engine = ARCHEngine()
    engine.boot()

    desc = CartridgeDescriptor(
        id="session-iso",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(voice_texture=("pure",))
        },
    )
    engine.registry.register(desc)

    session = engine.create_session(cartridge_id="session-iso")
    provider = MockProvider(MockProviderConfig(default_response="OK"))
    engine.run_session_turn(session.session_id, "hello", provider)

    reg_desc = engine.select_cartridge("session-iso")
    reg_mod = reg_desc.modulation_for_state("grounded_anchor")
    assert reg_mod.voice_texture == ("pure",)


# ══════════════════════════════════════════════════════════════════════
# 4. Serialization
# ══════════════════════════════════════════════════════════════════════


def test_persona_state_modulation_serialization_round_trip():
    mod = PersonaStateModulation(
        voice_texture=("v1", "v2"),
        signature_phrasing=("p1",),
        preferred_moves=("m1",),
        forbidden_moves=("m2",),
        lexical_bias=("l1",),
        metaphor_bias=("meta1",),
        humor_boundary="dry",
        warmth_boundary="restrained",
    )

    d = mod.as_dict()
    mod_deserialized = PersonaStateModulation.from_dict(d)

    assert mod_deserialized == mod
    assert mod_deserialized.as_dict() == d


def test_persona_state_modulation_empty_round_trip():
    mod = PersonaStateModulation()
    d = mod.as_dict()
    mod_deserialized = PersonaStateModulation.from_dict(d)

    assert mod_deserialized == mod


# ══════════════════════════════════════════════════════════════════════
# 5. Fingerprinting
# ══════════════════════════════════════════════════════════════════════


def test_fingerprint_changes_when_modulation_changes():
    snap1 = PersonaModulationSnapshot(
        cartridge_id="c1",
        selected_state_id="st1",
        has_modulation=True,
        voice_texture=("calm",),
    )
    snap2 = PersonaModulationSnapshot(
        cartridge_id="c1",
        selected_state_id="st1",
        has_modulation=True,
        voice_texture=("assertive",),
    )

    cs1 = CognitiveSnapshot(persona_modulation=snap1)
    cs2 = CognitiveSnapshot(persona_modulation=snap2)

    fp1 = cognitive_snapshot_fingerprint(cs1)
    fp2 = cognitive_snapshot_fingerprint(cs2)

    assert fp1 != fp2


def test_fingerprint_changes_for_each_of_the_eight_fields():
    base_kwargs = {
        "cartridge_id": "c1",
        "selected_state_id": "st1",
        "has_modulation": True,
        "voice_texture": ("v",),
        "signature_phrasing": ("s",),
        "preferred_moves": ("pm",),
        "forbidden_moves": ("fm",),
        "lexical_bias": ("lb",),
        "metaphor_bias": ("mb",),
        "humor_boundary": "hb",
        "warmth_boundary": "wb",
    }

    base_snap = PersonaModulationSnapshot(**base_kwargs)
    base_fp = cognitive_snapshot_fingerprint(CognitiveSnapshot(persona_modulation=base_snap))

    mutations = [
        {"voice_texture": ("v_changed",)},
        {"signature_phrasing": ("s_changed",)},
        {"preferred_moves": ("pm_changed",)},
        {"forbidden_moves": ("fm_changed",)},
        {"lexical_bias": ("lb_changed",)},
        {"metaphor_bias": ("mb_changed",)},
        {"humor_boundary": "hb_changed"},
        {"warmth_boundary": "wb_changed"},
    ]

    for mut in mutations:
        kwargs = dict(base_kwargs)
        kwargs.update(mut)
        mut_snap = PersonaModulationSnapshot(**kwargs)
        mut_fp = cognitive_snapshot_fingerprint(CognitiveSnapshot(persona_modulation=mut_snap))
        assert mut_fp != base_fp, f"Fingerprint did not change for mutation: {mut}"


def test_legacy_no_modulation_fingerprint_stability():
    cs_legacy = CognitiveSnapshot(persona_modulation=None)
    fp1 = cognitive_snapshot_fingerprint(cs_legacy)
    fp2 = cognitive_snapshot_fingerprint(cs_legacy)

    assert fp1 == fp2


# ══════════════════════════════════════════════════════════════════════
# 6. Replay
# ══════════════════════════════════════════════════════════════════════


def test_replay_produces_identical_fingerprint():
    inp = CognitiveReplayInput(user_text="Test replay consistency.")
    s1 = replay_cognitive_front_half(inp)
    s2 = replay_cognitive_front_half(inp)

    fp1 = cognitive_snapshot_fingerprint(s1)
    fp2 = cognitive_snapshot_fingerprint(s2)

    assert fp1 == fp2


# ══════════════════════════════════════════════════════════════════════
# 7. Authority Boundaries
# ══════════════════════════════════════════════════════════════════════


def test_modulation_does_not_alter_selected_state_or_tribunal():
    desc_plain = CartridgeDescriptor(id="plain-cart")

    desc_modulated = CartridgeDescriptor(
        id="mod-cart",
        state_modulations={
            "grounded_anchor": PersonaStateModulation(
                voice_texture=("imperative", "commanding"),
                forbidden_moves=("all",),
            )
        },
    )

    p = MockProvider(MockProviderConfig(default_response="OK"))

    res1 = run_enhanced_turn(
        user_text="Hello",
        provider=p,
        cartridge=desc_plain,
        packet_id="fixed-pkt",
    )
    res2 = run_enhanced_turn(
        user_text="Hello",
        provider=p,
        cartridge=desc_modulated,
        packet_id="fixed-pkt",
    )

    # State decision and Tribunal verdict remain unaffected by persona modulation
    assert res1.trace.tribunal.verdict["selected_state"] == res2.trace.tribunal.verdict["selected_state"]
    assert res1.trace.tribunal.verdict["selected_mode"] == res2.trace.tribunal.verdict["selected_mode"]
    assert res1.trace.tribunal.verdict["admissible"] == res2.trace.tribunal.verdict["admissible"]
    assert res1.trace.tribunal.verdict["authority"]["state_authorized"] == res2.trace.tribunal.verdict["authority"]["state_authorized"]
    assert res1.trace.tribunal.verdict["authority"]["mode_authorized"] == res2.trace.tribunal.verdict["authority"]["mode_authorized"]
    assert res1.trace.tribunal.verdict["authority"]["consensus_level"] == res2.trace.tribunal.verdict["authority"]["consensus_level"]
    assert res1.trace.pressure.pot == res2.trace.pressure.pot
    assert res1.degraded == res2.degraded == False
