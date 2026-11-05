from backend.arche.continuity_packet_from_state import (
    ContinuityHandoffPacket,
    build_continuity_handoff_packet,
)
from tests.helpers.state_continuity_chain import build_state_continuity_chain


def test_state_continuity_chain_builds_compact_handoff_packet():
    chain = build_state_continuity_chain(
        packet_id="packet_continuity_1",
        content="Candidate response only.",
        handoff="state_to_continuity_packet",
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
    payload = packet.as_payload()

    assert isinstance(packet, ContinuityHandoffPacket)
    assert packet.packet_id == "packet_continuity_1"
    assert packet.state_id == "St7"
    assert packet.mode_id == "811"
    assert packet.authorized is True
    assert packet.authority_source == "operator_override"
    assert packet.core_packet_id == "packet_continuity_1"
    assert packet.trust_packet_id == "packet_continuity_1"
    assert packet.model_request_id == chain.request.request_id
    assert packet.model_result_id == chain.delivery.metadata["model_result_id"]
    assert packet.delivery_text == "Candidate response only."
    assert packet.meaning_ids == [chain.meanings[0].meaning_id]
    assert packet.myth_ids == [chain.myths[0].myth_id]
    assert packet.seed_ids == [chain.seeds.seeds[0].seed_id]
    assert packet.seed_archive_packet_id == "packet_continuity_1"
    assert packet.metadata["source"] == "continuity_spine"
    assert packet.metadata["seed_count"] == 1
    assert packet.metadata["seed_event_count"] == 1
    assert packet.metadata["meaning_count"] == 1
    assert packet.metadata["myth_count"] == 1

    assert payload["packet_id"] == packet.packet_id
    assert payload["state"]["state_id"] == "St7"
    assert payload["state"]["mode_id"] == "811"
    assert payload["continuity"]["delivery_text"] == "Candidate response only."
    assert payload["continuity"]["meaning_ids"] == packet.meaning_ids
    assert payload["continuity"]["myth_ids"] == packet.myth_ids
    assert payload["continuity"]["seed_ids"] == packet.seed_ids
    assert payload["continuity"]["path"] == packet.continuity_path
    assert payload["metadata"]["source"] == "continuity_spine"
