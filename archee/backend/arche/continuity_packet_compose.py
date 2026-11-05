from __future__ import annotations

from typing import Any

from .archive_from_delivery import build_archive_trace_from_delivery
from .chronology import TimelineEntry
from .continuity_packet_from_state import ContinuityHandoffPacket
from .continuity_packet_from_state import build_continuity_handoff_packet
from .core_from_tribunal import build_core_assembly_from_tribunal
from .delivery import CandidateResponse
from .delivery_from_model import build_delivery_trace_from_model_trace
from .meaning_from_archive import build_meaning_records_from_archive_trace
from .model import ModelResult, ModelTrace
from .model_from_trust import build_model_request_from_trust
from .myth_from_meaning import build_myth_records_from_meanings
from .seed_from_myth import build_seed_trace_from_myths
from .state_mode import StateModeAuthority
from .trace_archive_bridge import archive_trace_from_seed_trace
from .tribunal_from_state import build_tribunal_authority_from_state
from .trust_from_core import build_trust_trace_from_core
from .verdict_from_authority import build_tribunal_verdict_from_authority


def compose_continuity_handoff_packet(
    *,
    authority: StateModeAuthority,
    packet_id: str,
    content: str,
    candidate_metadata: dict[str, Any] | None = None,
    result_metadata: dict[str, Any] | None = None,
    timeline: tuple[TimelineEntry, ...] | list[TimelineEntry] | None = None,
) -> ContinuityHandoffPacket:
    tribunal_authority = build_tribunal_authority_from_state(authority)
    verdict = build_tribunal_verdict_from_authority(tribunal_authority, packet_id=packet_id)
    core = build_core_assembly_from_tribunal(verdict=verdict)
    trust = build_trust_trace_from_core(core)
    request = build_model_request_from_trust(trust)

    candidate = CandidateResponse(
        packet_id=packet_id,
        content=content,
        metadata={"candidate_source": "continuity_packet", **(candidate_metadata or {})},
    )
    model = ModelTrace(
        packet_id=packet_id,
        request=request,
        result=ModelResult(
            request_id=request.request_id,
            packet_id=packet_id,
            candidate_response=candidate,
            status="completed",
            metadata={"result_source": "continuity_packet", **(result_metadata or {})},
        ),
    )

    delivery = build_delivery_trace_from_model_trace(model)
    delivery_archive = build_archive_trace_from_delivery(delivery)
    meanings = build_meaning_records_from_archive_trace(delivery_archive)
    myths = build_myth_records_from_meanings(meanings)
    seeds = build_seed_trace_from_myths(myths)
    seeds.packet_id = packet_id
    seed_archive = archive_trace_from_seed_trace(seeds)

    return build_continuity_handoff_packet(
        authority=authority,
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
        timeline=timeline,
    )
