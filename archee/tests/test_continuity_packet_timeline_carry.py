from backend.arche.chronology import ChronologyEvent, ChronologyEventChain, build_timeline
from backend.arche.continuity_packet_from_state import ContinuityHandoffPacket
from backend.arche.continuity_packet_surface import continuity_packet_payload
from backend.arche.continuity_packet_surface import continuity_packet_summary


def make_packet(*, timeline=()):
    return ContinuityHandoffPacket(
        packet_id="packet_001",
        state_id="St7",
        mode_id="811",
        authorized=True,
        authority_source="test",
        confidence=1.0,
        pressure=0.5,
        core_packet_id="core_001",
        trust_packet_id="trust_001",
        model_request_id="request_001",
        model_result_id="result_001",
        delivery_text="Delivered.",
        meaning_ids=["meaning_001"],
        myth_ids=["myth_001"],
        seed_ids=["seed_001"],
        seed_archive_packet_id="archive_001",
        continuity_path=["StateModeAuthority", "ArchiveTrace"],
        timeline=timeline,
        metadata={"source": "test_packet"},
    )


def test_continuity_packet_carries_empty_chronology_by_default():
    packet = make_packet()
    payload = continuity_packet_payload(packet)
    summary = continuity_packet_summary(packet)

    assert payload["chronology"] == {
        "timeline": [],
        "timeline_lines": [],
    }
    assert summary["timeline_count"] == 0
    assert summary["has_timeline"] is False


def test_continuity_packet_carries_timeline_without_building_it():
    event = ChronologyEvent(
        event_id="event_001",
        title="Chronos moved",
        summary="Chronology became ARCHE-owned.",
        source="B2G",
    )
    chain = ChronologyEventChain(
        chain_id="chain_001",
        events=(event,),
        source="B2G",
    )
    timeline = build_timeline(chain)
    packet = make_packet(timeline=timeline)

    payload = continuity_packet_payload(packet)
    summary = continuity_packet_summary(packet)

    assert payload["chronology"]["timeline"] == [timeline[0].to_dict()]
    assert payload["chronology"]["timeline_lines"] == [
        "timeline:1|event:event_001|when:unknown_time|title:Chronos moved|summary:Chronology became ARCHE-owned."
    ]
    assert summary["timeline_count"] == 1
    assert summary["has_timeline"] is True
