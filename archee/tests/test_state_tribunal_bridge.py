from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.tribunal_from_state import (
    build_tribunal_authorities_from_states,
    build_tribunal_authority_from_state,
)
from backend.arche.governance import TribunalAuthority


def test_state_authority_can_build_tribunal_authority_view():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    state_authority = StateModeAuthority(
        state=states["St4"],
        mode=modes["111"],
        authorized=False,
        source="reflection_trace",
        confidence=0.77,
        pressure=0.0,
        metadata={"trace_id": "trace_1", "handoff": "reflection_to_state"},
    )

    tribunal = build_tribunal_authority_from_state(state_authority)

    assert isinstance(tribunal, TribunalAuthority)
    assert tribunal.consensus_level == 0
    assert tribunal.forced_transition is False
    assert tribunal.state_authorized is False
    assert tribunal.mode_authorized is False
    assert tribunal.emergency_authorized is False
    assert tribunal.member_recommendations[0].member == "state_mode_authority"
    assert tribunal.member_recommendations[0].recommended_state == "St4"
    assert tribunal.member_recommendations[0].recommended_mode == "111"
    assert tribunal.member_recommendations[0].confidence == 0.77
    assert tribunal.member_recommendations[0].admissible is False
    assert tribunal.member_recommendations[0].rationale_packet["source"] == "reflection_trace"
    assert tribunal.metadata["source"] == "state_mode_authority"
    assert tribunal.metadata["authority_source"] == "reflection_trace"
    assert tribunal.metadata["handoff"] == "reflection_to_state"


def test_authorized_state_authority_changes_tribunal_flags_only():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    state_authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
    )

    tribunal = build_tribunal_authority_from_state(state_authority)

    assert tribunal.consensus_level == 1
    assert tribunal.state_authorized is True
    assert tribunal.mode_authorized is True
    assert tribunal.forced_transition is False
    assert tribunal.member_recommendations[0].admissible is True
    assert tribunal.admissible_pressure["state_mode_authority"] == 0.5


def test_state_authorities_can_build_tribunal_authorities():
    authorities = [
        StateModeAuthority(confidence=0.1),
        StateModeAuthority(confidence=0.9),
    ]

    tribunals = build_tribunal_authorities_from_states(authorities)

    assert len(tribunals) == 2
    assert [tribunal.member_recommendations[0].confidence for tribunal in tribunals] == [0.1, 0.9]
