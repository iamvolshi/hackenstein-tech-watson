from __future__ import annotations

from dataclasses import dataclass

from backend.arche.archive import ArchiveTrace
from backend.arche.archive_from_delivery import build_archive_trace_from_delivery
from backend.arche.core import CoreAssembly
from backend.arche.core_from_tribunal import build_core_assembly_from_tribunal
from backend.arche.delivery import CandidateResponse, DeliveryTrace
from backend.arche.delivery_from_model import build_delivery_trace_from_model_trace
from backend.arche.governance import TribunalAuthority, TribunalVerdict
from backend.arche.meaning import MeaningRecord, MythRecord
from backend.arche.meaning_from_archive import build_meaning_records_from_archive_trace
from backend.arche.model import ModelRequest, ModelResult, ModelTrace
from backend.arche.model_from_trust import build_model_request_from_trust
from backend.arche.myth_from_meaning import build_myth_records_from_meanings
from backend.arche.seed_from_myth import build_seed_trace_from_myths
from backend.arche.seeds import SeedTrace
from backend.arche.state_mode import StateModeAuthority, default_modes, default_states
from backend.arche.trace_archive_bridge import archive_trace_from_seed_trace
from backend.arche.tribunal_from_state import build_tribunal_authority_from_state
from backend.arche.trust_balancer import TrustBalanceTrace
from backend.arche.trust_from_core import build_trust_trace_from_core
from backend.arche.verdict_from_authority import build_tribunal_verdict_from_authority


@dataclass(slots=True)
class StateContinuityChain:
    authority: StateModeAuthority
    tribunal_authority: TribunalAuthority
    verdict: TribunalVerdict
    core: CoreAssembly
    trust: TrustBalanceTrace
    request: ModelRequest
    model: ModelTrace
    delivery: DeliveryTrace
    delivery_archive: ArchiveTrace
    meanings: list[MeaningRecord]
    myths: list[MythRecord]
    seeds: SeedTrace
    seed_archive: ArchiveTrace


def build_state_continuity_chain(
    *,
    packet_id: str = "packet_loop_1",
    content: str = "Candidate response only.",
    handoff: str = "state_to_continuity_loop",
) -> StateContinuityChain:
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}
    authority = StateModeAuthority(
        state=states["St7"],
        mode=modes["811"],
        authorized=True,
        source="operator_override",
        confidence=1.0,
        pressure=0.5,
        metadata={"handoff": handoff},
    )

    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id=packet_id)
    core = build_core_assembly_from_tribunal(verdict=verdict)
    trust = build_trust_trace_from_core(core)
    request = build_model_request_from_trust(trust)

    candidate = CandidateResponse(
        packet_id=packet_id,
        content=content,
        metadata={"candidate_source": "test"},
    )
    model = ModelTrace(
        packet_id=packet_id,
        request=request,
        result=ModelResult(
            request_id=request.request_id,
            packet_id=packet_id,
            candidate_response=candidate,
            status="completed",
            metadata={"result_source": "test"},
        ),
    )

    delivery = build_delivery_trace_from_model_trace(model)
    delivery_archive = build_archive_trace_from_delivery(delivery)
    meanings = build_meaning_records_from_archive_trace(delivery_archive)
    myths = build_myth_records_from_meanings(meanings)
    seeds = build_seed_trace_from_myths(myths)
    seeds.packet_id = packet_id
    seed_archive = archive_trace_from_seed_trace(seeds)

    return StateContinuityChain(
        authority=authority,
        tribunal_authority=tribunal_authority,
        verdict=verdict,
        core=core,
        trust=trust,
        request=request,
        model=model,
        delivery=delivery,
        delivery_archive=delivery_archive,
        meanings=meanings,
        myths=myths,
        seeds=seeds,
        seed_archive=seed_archive,
    )
