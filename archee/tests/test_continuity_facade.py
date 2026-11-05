from backend.arche.continuity import ContinuityHandoffPacket
from backend.arche.continuity import build_continuity_handoff_packet
from backend.arche.continuity import continuity_packet_ids
from backend.arche.continuity import continuity_packet_payload
from backend.arche.continuity import continuity_packet_summary
from tests.helpers.state_continuity_chain import build_state_continuity_chain


def test_continuity_facade_exports_helpers():
    chain = build_state_continuity_chain(
        packet_id="packet_facade_1",
        content="Facade response only.",
        handoff="state_to_continuity_facade",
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

    assert isinstance(packet, ContinuityHandoffPacket)
    assert continuity_packet_payload(packet)["packet_id"] == "packet_facade_1"
    assert continuity_packet_summary(packet)["delivery_text"] == "Facade response only."
    assert continuity_packet_ids(packet)["seed_ids"] == [chain.seeds.seeds[0].seed_id]
