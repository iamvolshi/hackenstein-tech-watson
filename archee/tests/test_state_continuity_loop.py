from backend.arche.archive import ArchiveTrace
from backend.arche.core import CoreAssembly
from backend.arche.delivery import DeliveryTrace
from backend.arche.meaning import MeaningRecord, MythRecord
from backend.arche.model import ModelTrace
from backend.arche.seeds import SeedTrace
from backend.arche.trust_balancer import TrustBalanceTrace
from tests.helpers.state_continuity_chain import build_state_continuity_chain


def test_state_authority_can_complete_inert_continuity_loop():
    chain = build_state_continuity_chain(
        packet_id="packet_loop_1",
        content="Candidate response only.",
        handoff="state_to_continuity_loop",
    )

    assert isinstance(chain.core, CoreAssembly)
    assert isinstance(chain.trust, TrustBalanceTrace)
    assert isinstance(chain.model, ModelTrace)
    assert isinstance(chain.delivery, DeliveryTrace)
    assert isinstance(chain.delivery_archive, ArchiveTrace)
    assert isinstance(chain.meanings[0], MeaningRecord)
    assert isinstance(chain.myths[0], MythRecord)
    assert isinstance(chain.seeds, SeedTrace)
    assert isinstance(chain.seed_archive, ArchiveTrace)

    assert chain.core.packet_id == "packet_loop_1"
    assert chain.trust.packet_id == "packet_loop_1"
    assert chain.request.packet_id == "packet_loop_1"
    assert chain.delivery.packet_id == "packet_loop_1"
    assert chain.delivery_archive.packet_id == "packet_loop_1"
    assert chain.seed_archive.packet_id == "packet_loop_1"

    assert chain.meanings[0].statement == "Candidate response only."
    assert chain.myths[0].statement == "Candidate response only."
    assert chain.seeds.seeds[0].evidence[0].summary == "Candidate response only."
    assert chain.seed_archive.snapshots[0].seed_events == list(chain.seeds.events)
    assert chain.seed_archive.metadata["source"] == "seed_trace"
    assert chain.seed_archive.metadata["seed_count"] == 1
    assert chain.seed_archive.metadata["event_count"] == 1
