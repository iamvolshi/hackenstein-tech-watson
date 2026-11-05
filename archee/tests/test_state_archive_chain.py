from backend.arche.archive import ArchiveSnapshot, ArchiveTrace
from backend.arche.archive_from_delivery import (
    build_archive_snapshot_from_delivery,
    build_archive_trace_from_delivery,
)
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.delivery import CandidateResponse
from backend.arche.delivery_from_model import build_delivery_trace_from_model_trace
from backend.arche.model import ModelResult, ModelTrace
from backend.arche.model_from_trust import build_model_request_from_trust
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


def _delivery_trace():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_to_archive"},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_archive_1")
    assembly = build_core_assembly_from_tribunal(verdict=verdict)
    trust_trace = build_trust_trace_from_core(assembly)
    model_request = build_model_request_from_trust(trust_trace)
    candidate = CandidateResponse(
        packet_id="packet_archive_1",
        content="Candidate response only.",
        metadata={"candidate_source": "test"},
    )
    model_trace = ModelTrace(
        packet_id="packet_archive_1",
        request=model_request,
        result=ModelResult(
            request_id=model_request.request_id,
            packet_id="packet_archive_1",
            candidate_response=candidate,
            status="completed",
            metadata={"result_source": "test"},
        ),
    )
    return build_delivery_trace_from_model_trace(model_trace)


def test_state_chain_can_reach_archive_snapshot():
    delivery_trace = _delivery_trace()

    snapshot = build_archive_snapshot_from_delivery(
        delivery_trace,
        expected={"delivered": True},
        observed={"archived": True},
        confidence=0.88,
    )

    assert isinstance(snapshot, ArchiveSnapshot)
    assert snapshot.packet_id == "packet_archive_1"
    assert snapshot.expression is delivery_trace.expression
    assert snapshot.outcome is not None
    assert snapshot.outcome.confidence == 0.88
    assert snapshot.outcome.expected == {"delivered": True}
    assert snapshot.outcome.observed == {"archived": True}
    assert snapshot.metadata["source"] == "delivery_trace"
    assert snapshot.metadata["candidate_source"] == "test"
    assert snapshot.metadata["result_source"] == "test"


def test_state_chain_can_reach_archive_trace():
    delivery_trace = _delivery_trace()

    archive_trace = build_archive_trace_from_delivery(delivery_trace)

    assert isinstance(archive_trace, ArchiveTrace)
    assert archive_trace.packet_id == "packet_archive_1"
    assert len(archive_trace.snapshots) == 1
    assert archive_trace.snapshots[0].expression is delivery_trace.expression
    assert archive_trace.metadata["source"] == "delivery_trace"
    assert archive_trace.metadata["candidate_source"] == "test"
    assert archive_trace.metadata["result_source"] == "test"
