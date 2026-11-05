from backend.arche.continuity_packet_from_state import build_continuity_handoff_packet
from backend.arche.continuity_packet_surface import (
    continuity_packet_ids,
    continuity_packet_payload,
    continuity_packet_summary,
)
from tests.helpers.state_continuity_chain import build_state_continuity_chain


def test_continuity_packet_surface_exposes_payload_summary_and_ids():
    chain = build_state_continuity_chain(
        packet_id="packet_surface_1",
        content="Surface response only.",
        handoff="state_to_continuity_surface",
    )
    packet = build_continuity_handoff_packet(
        authority=chain.authority,
        core=chain.core,
        trust=chain.trust,
        request=chain.request,
        model=chain.model,
        delivery=chain.delivery,
        delivery_archive=chain.delivery_archive,
        meanings=chain.meanings,
        myths=chain.myths,
        seeds=chain.seeds,
        seed_archive=chain.seed_archive,
    )

    payload = continuity_packet_payload(packet)
    summary = continuity_packet_summary(packet)
    ids = continuity_packet_ids(packet)

    assert payload == packet.as_payload()
    assert summary == {
        "packet_id": "packet_surface_1",
        "state_id": "St7",
        "mode_id": "811",
        "authorized": True,
        "delivery_text": "Surface response only.",
        "meaning_count": 1,
        "myth_count": 1,
        "seed_count": 1,
        "timeline_count": 0,
        "has_timeline": False,
        "path_length": len(packet.continuity_path),
        "source": "continuity_spine",
    }
    assert ids == {
        "meaning_ids": [chain.meanings[0].meaning_id],
        "myth_ids": [chain.myths[0].myth_id],
        "seed_ids": [chain.seeds.seeds[0].seed_id],
    }

    payload["continuity"]["meaning_ids"].append("mutated")
    ids["seed_ids"].append("mutated")

    assert packet.meaning_ids == [chain.meanings[0].meaning_id]
    assert packet.seed_ids == [chain.seeds.seeds[0].seed_id]
