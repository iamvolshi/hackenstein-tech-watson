from backend.arche.archive import ArchiveSnapshot, ArchiveTrace
from backend.arche.archive_from_delivery import build_archive_trace_from_delivery
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.delivery import CandidateResponse
from backend.arche.delivery_from_model import build_delivery_trace_from_model_trace
from backend.arche.meaning_from_archive import build_meaning_records_from_archive_trace
from backend.arche.model import ModelResult, ModelTrace
from backend.arche.model_from_trust import build_model_request_from_trust
from backend.arche.myth_from_meaning import build_myth_records_from_meanings
from backend.arche.seed_from_myth import build_seed_trace_from_myths
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.trace_archive_bridge import archive_trace_from_seed_trace, snapshot_from_seed_trace
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


def test_state_seed_trace_can_reach_archive_trace():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_to_seed_archive"},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_seed_archive_1")
    assembly = build_core_assembly_from_tribunal(verdict=verdict)
    trust_trace = build_trust_trace_from_core(assembly)
    model_request = build_model_request_from_trust(trust_trace)
    candidate = CandidateResponse(
        packet_id="packet_seed_archive_1",
        content="Candidate response only.",
        metadata={"candidate_source": "test"},
    )
    model_trace = ModelTrace(
        packet_id="packet_seed_archive_1",
        request=model_request,
        result=ModelResult(
            request_id=model_request.request_id,
            packet_id="packet_seed_archive_1",
            candidate_response=candidate,
            status="completed",
            metadata={"result_source": "test"},
        ),
    )
    delivery_trace = build_delivery_trace_from_model_trace(model_trace)
    delivery_archive_trace = build_archive_trace_from_delivery(delivery_trace)
    meanings = build_meaning_records_from_archive_trace(delivery_archive_trace)
    myths = build_myth_records_from_meanings(meanings)
    seed_trace = build_seed_trace_from_myths(myths)
    seed_trace.packet_id = "packet_seed_archive_1"

    snapshot = snapshot_from_seed_trace(seed_trace)
    archive_trace = archive_trace_from_seed_trace(seed_trace)
    archive_snapshot = archive_trace.snapshots[0]

    assert isinstance(snapshot, ArchiveSnapshot)
    assert isinstance(archive_trace, ArchiveTrace)
    assert isinstance(archive_snapshot, ArchiveSnapshot)
    assert snapshot.packet_id == "packet_seed_archive_1"
    assert archive_trace.packet_id == "packet_seed_archive_1"
    assert archive_snapshot.packet_id == snapshot.packet_id
    assert snapshot.seed_events == list(seed_trace.events)
    assert archive_snapshot.seed_events == snapshot.seed_events
    assert snapshot.metadata["source"] == "seed_trace"
    assert snapshot.metadata["seed_count"] == 1
    assert snapshot.metadata["event_count"] == 1
    assert archive_snapshot.metadata["source"] == "seed_trace"
    assert archive_snapshot.metadata["seed_count"] == 1
    assert archive_snapshot.metadata["event_count"] == 1
    assert archive_trace.metadata["source"] == "seed_trace"
    assert archive_trace.metadata["seed_count"] == 1
    assert archive_trace.metadata["event_count"] == 1
