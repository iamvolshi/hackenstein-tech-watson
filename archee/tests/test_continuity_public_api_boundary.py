from backend.arche import continuity
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states


def test_continuity_public_api_is_sufficient_for_downstream_use():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "public_api_boundary"},
    )

    packet = continuity.compose_continuity_handoff_packet(
        authority=authority,
        packet_id="packet_public_api_1",
        content="Public API response only.",
    )
    payload = continuity.continuity_packet_payload(packet)
    summary = continuity.continuity_packet_summary(packet)
    ids = continuity.continuity_packet_ids(packet)

    assert isinstance(packet, continuity.ContinuityHandoffPacket)
    assert payload["packet_id"] == "packet_public_api_1"
    assert payload["continuity"]["delivery_text"] == "Public API response only."
    assert summary["packet_id"] == "packet_public_api_1"
    assert summary["delivery_text"] == "Public API response only."
    assert len(ids["meaning_ids"]) == 1
    assert len(ids["myth_ids"]) == 1
    assert len(ids["seed_ids"]) == 1
