from backend.arche.archive_from_delivery import build_archive_trace_from_delivery
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.delivery import CandidateResponse
from backend.arche.delivery_from_model import build_delivery_trace_from_model_trace
from backend.arche.meaning import MeaningRecord, MeaningSource
from backend.arche.meaning_from_archive import build_meaning_records_from_archive_trace
from backend.arche.model import ModelResult, ModelTrace
from backend.arche.model_from_trust import build_model_request_from_trust
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


def test_state_chain_can_reach_meaning_record():
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": "state_to_meaning"},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id="packet_meaning_1")
    assembly = build_core_assembly_from_tribunal(verdict=verdict)
    trust_trace = build_trust_trace_from_core(assembly)
    model_request = build_model_request_from_trust(trust_trace)
    candidate = CandidateResponse(
        packet_id="packet_meaning_1",
        content="Candidate response only.",
        metadata={"candidate_source": "test"},
    )
    model_trace = ModelTrace(
        packet_id="packet_meaning_1",
        request=model_request,
        result=ModelResult(
            request_id=model_request.request_id,
            packet_id="packet_meaning_1",
            candidate_response=candidate,
            status="completed",
            metadata={"result_source": "test"},
        ),
    )
    delivery_trace = build_delivery_trace_from_model_trace(model_trace)
    archive_trace = build_archive_trace_from_delivery(delivery_trace)

    meaning_records = build_meaning_records_from_archive_trace(archive_trace)

    assert len(meaning_records) == 1
    meaning = meaning_records[0]
    assert isinstance(meaning, MeaningRecord)
    assert meaning.theme == "delivered_expression"
    assert meaning.statement == "Candidate response only."
    assert meaning.source == MeaningSource.ARCHIVE
    assert meaning.confidence == 0.0
    assert meaning.metadata["source"] == "delivery_trace"
    assert meaning.metadata["archive_source"] == "archive_snapshot"
    assert meaning.metadata["packet_id"] == "packet_meaning_1"
    assert meaning.metadata["candidate_source"] == "test"
    assert meaning.metadata["result_source"] == "test"
