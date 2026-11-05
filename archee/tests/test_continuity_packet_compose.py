from backend.arche import chronology
from backend.arche.continuity import compose_continuity_handoff_packet
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states


def make_authority() -> StateModeAuthority:
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    return StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_to_compose"},
    )


def test_compose_continuity_handoff_packet_from_state_authority():
    packet = compose_continuity_handoff_packet(
        authority=make_authority(),
        packet_id="packet_compose_1",
        content="Compose response only.",
        candidate_metadata={"candidate_check": "yes"},
        result_metadata={"result_check": "yes"},
    )
    payload = packet.as_payload()

    assert packet.packet_id == "packet_compose_1"
    assert packet.state_id == "St7"
    assert packet.mode_id == "811"
    assert packet.authorized is True
    assert packet.delivery_text == "Compose response only."
    assert packet.timeline == ()
    assert packet.metadata["source"] == "continuity_spine"
    assert packet.metadata["seed_count"] == 1
    assert packet.metadata["seed_event_count"] == 1
    assert packet.metadata["meaning_count"] == 1
    assert packet.metadata["myth_count"] == 1
    assert payload["continuity"]["delivery_text"] == "Compose response only."
    assert payload["state"]["source"] == "operator_override"
    assert payload["chronology"] == {"timeline": [], "timeline_lines": []}


def test_compose_continuity_handoff_packet_carries_existing_timeline():
    event = chronology.ChronologyEvent(
        event_id="event_001",
        title="Chronos carried",
        summary="Compose carried an already-built timeline.",
        source="B2J",
    )
    chain = chronology.ChronologyEventChain(
        chain_id="chain_001",
        events=(event,),
        source="B2J",
    )
    timeline = chronology.build_timeline(chain)

    packet = compose_continuity_handoff_packet(
        authority=make_authority(),
        packet_id="packet_compose_2",
        content="Compose response with timeline.",
        timeline=timeline,
    )
    payload = packet.as_payload()

    assert packet.timeline == timeline
    assert payload["chronology"]["timeline"] == [timeline[0].to_dict()]
    assert payload["chronology"]["timeline_lines"] == [
        "timeline:1|event:event_001|when:unknown_time|title:Chronos carried|summary:Compose carried an already-built timeline."
    ]
