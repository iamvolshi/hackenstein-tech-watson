"""Canonical turn runner for ARCHEngine.

This is the single production runtime path. It owns the full pipeline:

    packet -> observation -> hounds -> signals -> pressure ->
    whisperers -> tribunal (pressure + authority) -> communication state ->
    core -> trust -> prompt assembly -> provider -> delivery -> archive -> trace

The adapter layer (``run_session_turn``) handles session/cartridge/history
lookup and calls this function. This function knows nothing about HTTP,
sessions, or persistence.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from .cognitive_constants import (
    HOUND_SIGNAL_MAPPING_VERSION,
    SIGNAL_PRESSURE_MAPPING_VERSION,
)

from .archive_from_delivery import build_archive_snapshot_from_delivery
from .cartridge import CartridgeDescriptor
from .communication_state import get_communication_state
from .communication_state_from_tribunal import evaluate_tribunal_state_change
from .core import CoreAssembly, CoreContext, ResponseSeed
from .lord_runtime.investigation import LordFindings, run_lords
from .delivery import CandidateResponse, create_delivery_trace
from .hounds.perception import PerceptionHoundSuite
from .hounds.reason import ReasonHoundSuite
from .hounds.recall import RecallHoundSuite
from .hounds.reward import RewardHoundSuite
from .hounds.social import SocialHoundSuite
from .hounds.threat import ThreatHoundSuite
from .model import ModelRequest, ModelResult, ModelTrace
from .observation_packet import HoundBitfield, LordStamps, ObservationHeader, ObservationPacket, WhispererPiggybacks
from .packet import RawInput
from .persona_communication_packet import build_persona_communication_packet
from .persona_modulation_trace import build_persona_modulation_trace
from .pressure_from_signals import pressure_stack_from_signal_batch
from .prompt_assembler import PromptAssemblyContext, build_system_prompt
from .providers.base import BaseProvider
from .request_assembler import AssemblerContext, assemble_provider_request
from .signals_from_hounds import signal_batch_from_hound_results
from .state_mode import ModeDefinition, StateDefinition, StateModeAuthority, default_modes, default_states
from .tribunal_from_pressure import build_tribunal_verdict_from_pressure
from .tribunal_from_state import build_tribunal_authority_from_state
from .trust_balancer import TrustBalanceRequest, create_trust_balance_trace
from .turn_result import TurnEvent, TurnResult
from .persona_expression_conformance import evaluate_conformance
from .runtime_provenance import build_runtime_ledger
from .turn_runner import create_turn_trace
from .turn_trace import FullTurnTrace
from .verdict_from_authority import build_tribunal_verdict_from_authority
from .whisperers_from_pressure import build_whisperer_field_from_pressure


ENHANCED_TURN_RUNNER_VERSION = "0.3.1"


class StageDisposition(str, Enum):
    """Execution status for each pipeline stage."""

    EXECUTED = "executed"
    SYNTHETIC = "synthetic"
    BYPASSED = "bypassed"
    DEGRADED = "degraded"
    UNRESOLVED = "unresolved"
    FAILED = "failed"


_DISPOSITIONS_KEY = "stage_dispositions"
_TIMING_KEY = "stage_timing"


def _set_stage_disposition(trace: FullTurnTrace, stage: str, disposition: StageDisposition) -> None:
    dispositions: dict[str, str] = trace.metadata.setdefault(_DISPOSITIONS_KEY, {})
    dispositions[stage] = disposition.value


def _record_stage_timing(
    trace: FullTurnTrace, stage: str, started_at: float, completed_at: float,
) -> None:
    timing: dict[str, dict[str, float]] = trace.metadata.setdefault(_TIMING_KEY, {})
    timing[stage] = {
        "started_at": started_at,
        "completed_at": completed_at,
        "duration_ms": round((completed_at - started_at) * 1000, 2),
    }


def _timed_stage(trace: FullTurnTrace, stage: str, disposition: StageDisposition) -> None:
    """Record disposition and timing for a stage that has just completed.

    Call this immediately after the stage completes. The stage must have
    recorded its start time via ``_start_stage``.
    """
    now = time.monotonic()
    _set_stage_disposition(trace, stage, disposition)
    started = trace.metadata.setdefault("_stage_starts", {}).pop(stage, now)
    _record_stage_timing(trace, stage, started, now)


def _start_stage(trace: FullTurnTrace, stage: str) -> None:
    """Record the monotonic start time for a stage."""
    trace.metadata.setdefault("_stage_starts", {})[stage] = time.monotonic()


def run_enhanced_turn(
    user_text: str,
    provider: BaseProvider,
    *,
    packet_id: str | None = None,
    state_id: str = "St0",
    mode_id: str = "000",
    persona_id: str | None = None,
    cartridge: CartridgeDescriptor | None = None,
    communication_state_id: str = "St0",
    current_communication_state_id: str = "St0",
    communication_state_turns: int = 1,
    temperature: float | None = None,
    max_tokens: int | None = None,
    history: tuple[tuple[str, str | None], ...] = (),
    metadata: dict[str, Any] | None = None,
) -> TurnResult:
    """Run one full turn through the canonical runtime pipeline.

    Parameters
    ----------
    user_text
        The raw user input string.
    provider
        A ``BaseProvider`` instance (e.g. ``MockProvider`` or
        ``OpenRouterProvider``).
    packet_id
        Optional explicit packet id; auto-generated when absent.
    state_id, mode_id
        Operating state and mode identifiers (St0-St9, 000-911).
    persona_id
        Optional persona identifier override.
    cartridge
        Resolved ``CartridgeDescriptor`` with identity and modulation.
    communication_state_id
        The communication state slot for this turn.
    current_communication_state_id
        The communication state the session was in before this turn.
    communication_state_turns
        Number of turns the session has spent in the current state.
    temperature
        Model sampling temperature (None = use default 0.7).
    max_tokens
        Maximum tokens for the model response.
    history
        Prior turn pairs ``(user_message, response_content)`` in
        oldest-to-newest order.
    metadata
        Additional metadata forwarded into trace and telemetry.

    Returns
    -------
    TurnResult
        Canonical result envelope carrying ``ProviderResponse``,
        ``FullTurnTrace``, and all pipeline handoffs.
    """
    active_persona_id = persona_id or (cartridge.id if cartridge is not None else None)
    active_packet_id = packet_id or f"packet-{uuid4()}"
    state = _select_state(state_id)
    mode = _select_mode(mode_id)
    active_cartridge = cartridge or CartridgeDescriptor(
        id=active_persona_id or "anonymous",
        name=active_persona_id or "Anonymous Persona",
    )

    events: list[TurnEvent] = []
    bypassed: list[str] = []
    degraded = False

    def _emit(event: str, stage: str | None = None) -> None:
        events.append(TurnEvent(event=event, stage=stage, packet_id=active_packet_id))

    _emit("turn_started", stage="pipeline")
    trace = create_turn_trace(packet_id=active_packet_id)
    trace.metadata.update(
        {
            "runner": "canonical",
            "enhanced_turn_runner_version": ENHANCED_TURN_RUNNER_VERSION,
            "hound_signal_mapping_version": HOUND_SIGNAL_MAPPING_VERSION,
            "signal_pressure_mapping_version": SIGNAL_PRESSURE_MAPPING_VERSION,
            "persona_id": active_persona_id,
            **(metadata or {}),
        }
    )
    trace.notes.append("Canonical runtime pipeline started.")



    # ── packet / observation stage ─────────────────────────────────────
    _emit("packet_created", stage="packet")
    trace.packet.packet_id = active_packet_id
    trace.packet.raw_input = RawInput(
        origin="user_text",
        content=user_text,
        metadata={"persona_id": active_persona_id, "runner": "canonical"},
    )
    trace.packet.metadata.update({"runner": "canonical"})
    trace.packet.notes.append("Raw user text captured.")

    observation = ObservationPacket(
        header=ObservationHeader(packet_id=uuid4()),
        hound_bitfield=HoundBitfield(),
        lord_stamps=LordStamps(),
        whisperer_piggybacks=WhispererPiggybacks(),
        metadata={"runner": "canonical", "packet_id": active_packet_id},
    )
    _set_stage_disposition(trace, "packet", StageDisposition.EXECUTED)

    # ── threat hounds ──────────────────────────────────────────────────
    _emit("threat_hounds_run", stage="hounds")
    try:
        threat_results = ThreatHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "threat_hounds", StageDisposition.EXECUTED)
    except Exception:
        threat_results = []
        degraded = True
        _set_stage_disposition(trace, "threat_hounds", StageDisposition.FAILED)
        trace.notes.append("Threat hounds failed.")
    trace.packet.metadata.update({
        "threat_hound_count": len(threat_results),
        "threat_detections": sum(1 for r in threat_results if r.detected),
    })

    # ── perception hounds ──────────────────────────────────────────────
    _emit("perception_hounds_run", stage="hounds")
    try:
        perception_results = PerceptionHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "perception_hounds", StageDisposition.EXECUTED)
    except Exception:
        perception_results = []
        degraded = True
        _set_stage_disposition(trace, "perception_hounds", StageDisposition.FAILED)
        trace.notes.append("Perception hounds failed.")
    trace.packet.metadata.update({
        "perception_hound_count": len(perception_results),
        "perception_detections": sum(1 for r in perception_results if r.detected),
    })

    # ── reason hounds ──────────────────────────────────────────────────
    _emit("reason_hounds_run", stage="hounds")
    try:
        reason_results = ReasonHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "reason_hounds", StageDisposition.EXECUTED)
    except Exception:
        reason_results = []
        degraded = True
        _set_stage_disposition(trace, "reason_hounds", StageDisposition.FAILED)
        trace.notes.append("Reason hounds failed.")
    trace.packet.metadata.update({
        "reason_hound_count": len(reason_results),
        "reason_detections": sum(1 for r in reason_results if r.detected),
    })

    # ── recall hounds ──────────────────────────────────────────────────
    _emit("recall_hounds_run", stage="hounds")
    try:
        recall_results = RecallHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "recall_hounds", StageDisposition.EXECUTED)
    except Exception:
        recall_results = []
        degraded = True
        _set_stage_disposition(trace, "recall_hounds", StageDisposition.FAILED)
        trace.notes.append("Recall hounds failed.")
    trace.packet.metadata.update({
        "recall_hound_count": len(recall_results),
        "recall_detections": sum(1 for r in recall_results if r.detected),
    })

    # ── social hounds ──────────────────────────────────────────────────
    _emit("social_hounds_run", stage="hounds")
    try:
        social_results = SocialHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "social_hounds", StageDisposition.EXECUTED)
    except Exception:
        social_results = []
        degraded = True
        _set_stage_disposition(trace, "social_hounds", StageDisposition.FAILED)
        trace.notes.append("Social hounds failed.")
    trace.packet.metadata.update({
        "social_hound_count": len(social_results),
        "social_detections": sum(1 for r in social_results if r.detected),
    })

    # ── reward hounds ──────────────────────────────────────────────────
    _emit("reward_hounds_run", stage="hounds")
    try:
        reward_results = RewardHoundSuite().run(observation, user_text)
        _set_stage_disposition(trace, "reward_hounds", StageDisposition.EXECUTED)
    except Exception:
        reward_results = []
        degraded = True
        _set_stage_disposition(trace, "reward_hounds", StageDisposition.FAILED)
        trace.notes.append("Reward hounds failed.")
    trace.packet.metadata.update({
        "reward_hound_count": len(reward_results),
        "reward_detections": sum(1 for r in reward_results if r.detected),
    })

    # ── lords: investigate hound evidence (parallel path to Core) ─────
    _emit("lords_investigating", stage="lords")
    all_results = threat_results + perception_results + reason_results + recall_results + social_results + reward_results
    try:
        lord_findings: LordFindings | None = run_lords(
            all_results,
            packet_id=active_packet_id,
            turn_id=active_packet_id,
        )
        _set_stage_disposition(trace, "lords", StageDisposition.EXECUTED)
    except Exception:
        lord_findings = None
        degraded = True
        _set_stage_disposition(trace, "lords", StageDisposition.FAILED)
        trace.notes.append("Lord investigations failed.")
    trace.packet.metadata.update({
        "lord_investigation_count": lord_findings.investigation_count if lord_findings else 0,
        "lord_finding_count": len(lord_findings.findings) if lord_findings else 0,
    })

    # ── signals ────────────────────────────────────────────────────────
    _emit("signals_created", stage="signals")
    signal_batch = signal_batch_from_hound_results(all_results, packet_id=active_packet_id)
    _set_stage_disposition(trace, "signals", StageDisposition.EXECUTED)
    trace.packet.metadata.update({
        "total_hound_results": len(all_results),
        "signal_count": len(signal_batch.signals),
        "active_signal_count": sum(1 for s in signal_batch.signals if s.weight > 0.0),
    })

    # ── pressure ───────────────────────────────────────────────────────
    _emit("pressure_built", stage="pressure")
    pressure_stack = pressure_stack_from_signal_batch(signal_batch)
    trace.pressure.stack = pressure_stack
    trace.pressure.metadata.update({
        "total_pressure": pressure_stack.total_pressure,
        "admissible_pressure": pressure_stack.admissible_pressure,
        "packet_count": len(pressure_stack.packets),
    })
    trace.pressure.notes.append("Pressure built from signals.")
    _set_stage_disposition(trace, "pressure", StageDisposition.EXECUTED)

    # ── whisperers ─────────────────────────────────────────────────────
    _emit("whisperers_evaluated", stage="whisperers")
    whisperer_field = build_whisperer_field_from_pressure(pressure_stack)
    trace.whisperers = whisperer_field
    trace.notes.append("Whisperer field built from pressure.")
    _set_stage_disposition(trace, "whisperers", StageDisposition.EXECUTED)

    # ── tribunal: pressure verdict ─────────────────────────────────────
    _emit("tribunal_pressure_verdict", stage="tribunal")
    pressure_verdict = build_tribunal_verdict_from_pressure(
        stack=pressure_stack,
        whisperers=whisperer_field,
    )
    _set_stage_disposition(trace, "tribunal_pressure", StageDisposition.EXECUTED)

    # ── tribunal: authority verdict ────────────────────────────────────
    _emit("tribunal_authority_verdict", stage="tribunal")
    authority = StateModeAuthority(
        state=state,
        mode=mode,
        authorized=True,
        source="canonical_runtime",
        confidence=1.0,
        pressure=0.7,
        metadata={"state_id": state.state_id, "mode_id": mode.mode_id},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    authority_verdict = build_tribunal_verdict_from_authority(
        tribunal_authority,
        packet_id=active_packet_id,
    )
    _set_stage_disposition(trace, "tribunal_authority", StageDisposition.EXECUTED)

    # ── tribunal: merge into communication verdict ─────────────────────
    _emit("communication_state_evaluated", stage="tribunal")
    # Use the communication state (not operating state) as the verdict's
    # selected_state so the transition evaluator evaluates the correct
    # candidate against the current communication state.
    authority_verdict.selected_state = communication_state_id
    if tribunal_authority.member_recommendations:
        tribunal_authority.member_recommendations[0].recommended_state = communication_state_id
    for rec in pressure_verdict.authority.member_recommendations:
        authority_verdict.authority.member_recommendations.append(rec)
    authority_verdict.admissible = authority_verdict.admissible or pressure_verdict.admissible

    communication_verdict = authority_verdict
    trace.tribunal.authority = tribunal_authority.as_dict()
    trace.tribunal.verdict = communication_verdict.as_dict()
    trace.tribunal.notes.append("Pressure signals merged into authority verdict.")
    _set_stage_disposition(trace, "tribunal", StageDisposition.EXECUTED)

    # ── communication state transition ─────────────────────────────────
    _emit("communication_state_transition", stage="communication")
    communication_transition = evaluate_tribunal_state_change(
        verdict=communication_verdict,
        current_state_id=current_communication_state_id,
        turns_in_current_state=communication_state_turns,
    )
    persona_packet = build_persona_communication_packet(
        cartridge=active_cartridge,
        transition=communication_transition,
    )
    trace.tribunal.metadata.update(
        {
            "communication_state_id": persona_packet.state_id,
            "communication_state_slot": persona_packet.canonical_slot,
            "communication_state_transition": communication_transition.disposition.value,
            "communication_state_reasons": communication_transition.reasons,
        }
    )
    trace.tribunal.notes.append("Signal-driven communication state evaluated.")
    _set_stage_disposition(trace, "communication", StageDisposition.EXECUTED)

    # ── core assembly ─────────────────────────────────────────────────
    _emit("core_assembled", stage="core")
    lord_findings_dict = {}
    if lord_findings is not None:
        lord_findings_dict = {
            "investigation_count": lord_findings.investigation_count,
            "active_investigation_count": lord_findings.active_investigation_count,
            "concluded_count": lord_findings.concluded_count,
            "findings": [
                {
                    "lord_id": f.lord_id,
                    "subject": f.subject,
                    "lifecycle_stage": f.lifecycle_stage,
                    "confidence": f.confidence,
                    "weight": f.weight,
                    "finding": f.finding,
                }
                for f in lord_findings.findings
            ],
        }

    core_context = CoreContext(
        packet_id=active_packet_id,
        state_mode_authority=authority,
        lord_findings=lord_findings,
        memory_context={"persona_id": active_persona_id} if active_persona_id else {},
        metadata={
            "runner": "canonical",
            "communication_state_id": persona_packet.state_id,
            "communication_state_slot": persona_packet.canonical_slot,
        },
    )
    response_seed = ResponseSeed(
        packet_id=active_packet_id,
        purpose="respond",
        authority_context={"state_id": state.state_id, "mode_id": mode.mode_id},
        evidence_context={
            "user_text": user_text,
            "lord_findings": lord_findings_dict,
        },
        constraints={},
        metadata={
            "runner": "canonical",
            "communication_state_id": persona_packet.state_id,
            "communication_state_slot": persona_packet.canonical_slot,
        },
    )
    core_assembly = CoreAssembly(
        packet_id=active_packet_id,
        context=core_context,
        response_seed=response_seed,
        metadata={"runner": "canonical"},
    )
    trace.core.packet_id = active_packet_id
    trace.core.context = core_context
    trace.core.assembly = core_assembly
    trace.core.notes.append("Core assembled response seed.")
    _set_stage_disposition(trace, "core", StageDisposition.EXECUTED)

    # ── trust balancer ────────────────────────────────────────────────
    _emit("trust_balancing", stage="trust_balancer")
    trust_request = TrustBalanceRequest(
        packet_id=active_packet_id,
        core_seed=response_seed.as_dict(),
        authority_context={"state_id": state.state_id, "mode_id": mode.mode_id},
        constraints={},
        metadata={"runner": "canonical"},
    )
    trace.trust_balancer = create_trust_balance_trace(trust_request)
    trace.trust_balancer.notes.append("TRUST route resolved.")
    _set_stage_disposition(trace, "trust_balancer", StageDisposition.EXECUTED)

    # ── prompt assembly ───────────────────────────────────────────────
    _emit("prompt_assembly", stage="prompt")
    try:
        state_def = get_communication_state(persona_packet.state_id)
    except KeyError:
        state_def = None

    active_modulation = active_cartridge.modulation_for_state(
        persona_packet.state_id
    ) if state_def else None

    mod_trace = build_persona_modulation_trace(
        cartridge=active_cartridge,
        state_id=persona_packet.state_id,
        modulation=active_modulation,
        state_ref=state_def if state_def else persona_packet.state_id,
    )
    trace.persona_modulation = mod_trace

    prompt_ctx = PromptAssemblyContext(
        cartridge=active_cartridge,
        state_definition=state_def,
        persona_modulation=active_modulation,
        mode_id=mode_id,
    )
    system_prompt = build_system_prompt(prompt_ctx)
    _set_stage_disposition(trace, "prompt", StageDisposition.EXECUTED)

    # ── provider request assembly ─────────────────────────────────────
    _emit("request_assembly", stage="provider")
    ctx = AssemblerContext(
        packet_id=active_packet_id,
        user_input=user_text,
        cartridge=active_cartridge,
        session_metadata={},
        history=history,
        system_prompt_override=system_prompt,
    )
    resolved_temperature = temperature if temperature is not None else 0.7
    provider_request = assemble_provider_request(
        ctx,
        temperature=resolved_temperature,
        max_tokens=max_tokens,
    )
    _set_stage_disposition(trace, "request", StageDisposition.EXECUTED)

    # ── provider call ─────────────────────────────────────────────────
    _emit("provider_called", stage="provider")
    try:
        provider_response = provider.generate(provider_request)
        _set_stage_disposition(trace, "provider", StageDisposition.EXECUTED)
    except Exception:
        _emit("provider_failed", stage="provider")
        _set_stage_disposition(trace, "provider", StageDisposition.FAILED)
        degraded = True
        raise

    # ── model result ──────────────────────────────────────────────────
    _emit("model_result_created", stage="model")
    candidate = CandidateResponse(
        packet_id=active_packet_id,
        content=provider_response.content,
        source="llm",
        metadata={
            "model": provider_response.model or "",
            "usage": provider_response.usage,
        },
    )
    model_request = ModelRequest(
        packet_id=active_packet_id,
        response_seed=response_seed,
        persona_communication_packet=persona_packet,
        trust_decision=trace.trust_balancer.decision,
        route=trace.trust_balancer.decision.selected_route,
        constraints={},
        status="authorized",
        metadata={"runner": "canonical"},
    )
    model_result = ModelResult(
        request_id=model_request.request_id,
        packet_id=active_packet_id,
        candidate_response=candidate,
        status="completed",
        metadata={
            "model": provider_response.model or "",
            "runner": "canonical",
        },
    )
    trace.model = ModelTrace(
        packet_id=active_packet_id,
        request=model_request,
        result=model_result,
        notes=["Provider response captured."],
        metadata={
            "runner": "canonical",
            "communication_state_id": persona_packet.state_id,
            "communication_state_slot": persona_packet.canonical_slot,
        },
    )
    _set_stage_disposition(trace, "model", StageDisposition.EXECUTED)
    # Compute deterministic conformance evidence for the assistant response
    conformance = evaluate_conformance(trace.persona_modulation, provider_response.content)

    # Build runtime provenance ledger
    _now_ts = datetime.now(timezone.utc).isoformat()
    runtime_ledger = build_runtime_ledger(
        turn_id=model_request.request_id,
        session_id=model_request.request_id,
        provider=provider.__class__.__name__,
        model=provider_response.model or "",
        request_timestamp=_now_ts,
        response_timestamp=_now_ts,
        duration_ms=trace.metadata.get("stage_timing", {}).get("model", {}).get("duration_ms", 0.0),
        response_text=provider_response.content,
        prompt_text=system_prompt,
        effective_persona=active_persona_id or "",
        effective_state=state.state_id,
        effective_mode=mode.mode_id,
        modulation_dict=trace.persona_modulation.as_dict(),
        cartridge_identifier=active_cartridge.id,
        cartridge_version=active_cartridge.version,
        communication_state=persona_packet.state_id,
        trace_metadata=trace.metadata,
        conformance_dict=conformance.as_dict() if conformance else {},
        warning_count=sum(1 for n in trace.notes if "warning" in n.lower()),
        error_count=sum(1 for n in trace.notes if "error" in n.lower() or "failed" in n.lower()),
    )

    # ── delivery room ─────────────────────────────────────────────────
    _emit("delivery_processing", stage="delivery")
    delivery_trace = create_delivery_trace(
        raw_text=provider_response.content,
        packet_id=active_packet_id,
        request_id=model_request.request_id,
        state_id=state.state_id,
        mode_id=mode.mode_id,
        metadata={
            "runner": "canonical",
            "persona_id": active_persona_id,
            "communication_state_id": persona_packet.state_id,
            "communication_state_slot": persona_packet.canonical_slot,
        },
    )
    trace.delivery = delivery_trace
    trace.notes.append("Delivery Room processed.")
    _set_stage_disposition(trace, "delivery", StageDisposition.EXECUTED)

    # ── archive snapshot ──────────────────────────────────────────────
    _emit("archive_captured", stage="archive")
    archive_snapshot = build_archive_snapshot_from_delivery(delivery_trace)
    trace.archive.snapshots.append(archive_snapshot)
    trace.archive.notes.append("Delivery expression archived as snapshot.")
    _set_stage_disposition(trace, "archive", StageDisposition.EXECUTED)

    _emit("turn_completed", stage="pipeline")
    trace.notes.append("Canonical runtime pipeline completed.")

    return TurnResult(
        response=provider_response,
        trace=trace,
        core_assembly=core_assembly,
        trust_trace=trace.trust_balancer,
        delivery_trace=delivery_trace,
        archive_snapshot=archive_snapshot,
        persona_modulation_trace=trace.persona_modulation,
        events=tuple(events),
        degraded=degraded,
        bypassed_stages=tuple(bypassed),
        persona_expression_conformance=conformance,
        runtime_ledger=runtime_ledger
    )


def _select_state(state_id: str) -> StateDefinition:
    """Return a default state by id, falling back to Baseline."""
    states = {state.state_id: state for state in default_states()}
    return states.get(state_id, states["St0"])


def _select_mode(mode_id: str) -> ModeDefinition:
    """Return a default mode by id, falling back to Conversation."""
    modes = {mode.mode_id: mode for mode in default_modes()}
    return modes.get(mode_id, modes["000"])
