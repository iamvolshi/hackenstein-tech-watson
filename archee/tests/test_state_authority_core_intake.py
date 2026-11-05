from backend.arche.core import CoreAssembly
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


def test_state_authority_can_reach_core_assembly_when_authorized():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_authority_to_core"},
    )

    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_state_core_1")
    assembly = build_core_assembly_from_tribunal(verdict=verdict)

    assert isinstance(assembly, CoreAssembly)
    assert assembly.packet_id == "packet_state_core_1"
    assert assembly.context.tribunal_verdict is verdict
    assert assembly.response_seed.packet_id == "packet_state_core_1"
    assert assembly.response_seed.constraints["admissible"] is True
    assert assembly.response_seed.constraints["state_authorized"] is True
    assert assembly.response_seed.constraints["mode_authorized"] is True
    assert assembly.response_seed.unresolved == []
    assert assembly.response_seed.evidence_context["tribunal_verdict"]["selected_state"] == "St7"
    assert assembly.response_seed.evidence_context["tribunal_verdict"]["selected_mode"] == "811"


def test_state_authority_reaches_core_assembly_without_authorizing_behavior():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St4"],
        mode=modes["111"],
        authorized=False,
        source="reflection_trace",
        confidence=0.77,
        metadata={"handoff": "reflection_to_core"},
    )

    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_state_core_2")
    assembly = build_core_assembly_from_tribunal(verdict=verdict)

    assert isinstance(assembly, CoreAssembly)
    assert assembly.packet_id == "packet_state_core_2"
    assert assembly.response_seed.constraints["admissible"] is False
    assert assembly.response_seed.constraints["state_authorized"] is False
    assert assembly.response_seed.constraints["mode_authorized"] is False
    assert assembly.response_seed.unresolved == ["tribunal_admissibility_unresolved"]
    assert assembly.response_seed.evidence_context["tribunal_verdict"]["selected_state"] is None
    assert assembly.response_seed.evidence_context["tribunal_verdict"]["selected_mode"] is None
