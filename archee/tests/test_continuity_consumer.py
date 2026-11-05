from backend.arche import continuity
from backend.arche.continuity_consumer import ContinuityConsumerView
from backend.arche.continuity_consumer import build_continuity_consumer_view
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
        metadata={"handoff": "state_to_consumer"},
    )


def test_continuity_consumer_accepts_public_api_outputs():
    packet = continuity.compose_continuity_handoff_packet(
        authority=make_authority(),
        packet_id="packet_consumer_1",
        content="Consumer response only.",
    )
    view = build_continuity_consumer_view(
        payload=continuity.continuity_packet_payload(packet),
        summary=continuity.continuity_packet_summary(packet),
        ids=continuity.continuity_packet_ids(packet),
    )

    assert isinstance(view, ContinuityConsumerView)
    assert view.packet_id == "packet_consumer_1"
    assert view.state_id == "St7"
    assert view.mode_id == "811"
    assert view.authorized is True
    assert view.delivery_text == "Consumer response only."
    assert len(view.meaning_ids) == 1
    assert len(view.myth_ids) == 1
    assert len(view.seed_ids) == 1
    assert view.timeline_count == 0
    assert view.timeline_lines == []
    assert view.metadata["source"] == "continuity_public_api"
    assert view.as_prompt_lines() == [
        "packet_id=packet_consumer_1",
        "state_id=St7",
        "mode_id=811",
        "authorized=True",
        "delivery_text=Consumer response only.",
        f"meaning_ids={view.meaning_ids[0]}",
        f"myth_ids={view.myth_ids[0]}",
        f"seed_ids={view.seed_ids[0]}",
        "timeline_count=0",
    ]


def test_continuity_consumer_accepts_timeline_lines_from_public_payload():
    view = build_continuity_consumer_view(
        payload={
            "packet_id": "packet_consumer_2",
            "state": {"state_id": "St7", "mode_id": "811", "authorized": True},
            "continuity": {"delivery_text": "Consumer response with timeline."},
            "chronology": {
                "timeline_lines": [
                    "timeline:1|event:event_001|when:unknown_time|title:First event|summary:First event happened."
                ]
            },
        },
        summary={
            "packet_id": "packet_consumer_2",
            "state_id": "St7",
            "mode_id": "811",
            "authorized": True,
            "delivery_text": "Consumer response with timeline.",
            "timeline_count": 1,
            "source": "continuity_spine",
        },
        ids={"meaning_ids": [], "myth_ids": [], "seed_ids": []},
    )

    assert view.timeline_count == 1
    assert view.timeline_lines == [
        "timeline:1|event:event_001|when:unknown_time|title:First event|summary:First event happened."
    ]
    assert view.as_prompt_lines()[-2:] == [
        "timeline_count=1",
        "timeline:1|event:event_001|when:unknown_time|title:First event|summary:First event happened.",
    ]
