"""Replay validation for the cognitive front half.

This module provides a deterministic replay path that reproduces the
cognitive front half result without calling a provider, without session
persistence, and without generating any trace or turn record.

``replay_cognitive_front_half`` is the public entry point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .cognitive_constants import (
    HOUND_SIGNAL_MAPPING_VERSION,
    SIGNAL_PRESSURE_MAPPING_VERSION,
)
from .cognitive_snapshot import (
    CognitiveSnapshot,
    build_cognitive_snapshot,
)
from .communication_state import get_communication_state
from .communication_state_from_tribunal import evaluate_tribunal_state_change
from .communication_state_transition import TransitionDecision
from .governance import TribunalVerdict
from .hounds.perception import PerceptionHoundSuite
from .hounds.reason import ReasonHoundSuite
from .hounds.recall import RecallHoundSuite
from .hounds.reward import RewardHoundSuite
from .hounds.social import SocialHoundSuite
from .hounds.threat import ThreatHoundSuite
from .lord_runtime.investigation import LordFindings, run_lords
from .observation_packet import HoundBitfield, ObservationPacket
from .persona_communication_packet import build_persona_communication_packet
from .pressure import PressureStack
from .pressure_from_signals import pressure_stack_from_signal_batch
from .signals import SignalBatch
from .signals_from_hounds import signal_batch_from_hound_results
from .state_mode import ModeDefinition, StateDefinition, StateModeAuthority, default_modes, default_states
from .tribunal_from_pressure import build_tribunal_verdict_from_pressure
from .tribunal_from_state import build_tribunal_authority_from_state
from .turn_trace import FullTurnTrace
from .verdict_from_authority import build_tribunal_verdict_from_authority
from .whisperers_from_pressure import build_whisperer_field_from_pressure


@dataclass(frozen=True, slots=True)
class CognitiveReplayInput:
    """Complete semantic input required to reproduce the cognitive front half.

    No wall-clock timestamps, session IDs, or provider references.
    Mapping versions are included to detect stale replays.
    """

    user_text: str
    communication_state_id: str = "St0"
    current_communication_state_id: str = "St0"
    communication_state_turns: int = 1
    state_id: str = "St0"
    mode_id: str = "000"
    hound_signal_mapping_version: int = HOUND_SIGNAL_MAPPING_VERSION
    signal_pressure_mapping_version: int = SIGNAL_PRESSURE_MAPPING_VERSION

    def validate(self) -> None:
        """Validate that mapping versions match the current runtime.

        Raises ValueError on version mismatch so stale replays fail fast.
        """
        if self.hound_signal_mapping_version != HOUND_SIGNAL_MAPPING_VERSION:
            raise ValueError(
                f"Hound->Signal mapping version mismatch: "
                f"replay has {self.hound_signal_mapping_version}, "
                f"runtime has {HOUND_SIGNAL_MAPPING_VERSION}"
            )
        if self.signal_pressure_mapping_version != SIGNAL_PRESSURE_MAPPING_VERSION:
            raise ValueError(
                f"Signal->Pressure mapping version mismatch: "
                f"replay has {self.signal_pressure_mapping_version}, "
                f"runtime has {SIGNAL_PRESSURE_MAPPING_VERSION}"
            )


def _select_state(state_id: str) -> StateDefinition:
    states = {s.state_id: s for s in default_states()}
    return states.get(state_id, states["St0"])


def _select_mode(mode_id: str) -> ModeDefinition:
    modes = {m.mode_id: m for m in default_modes()}
    return modes.get(mode_id, modes["000"])


def _build_replay_trace(title: str = "replay") -> FullTurnTrace:
    """Create a minimal FullTurnTrace for snapshot building.

    This is NOT a production trace. It has no trace_id dependency,
    no provider data, and no real timestamps.
    """
    trace = FullTurnTrace(packet_id="replay")
    trace.metadata["runner"] = "replay"
    trace.metadata["stage_dispositions"] = {}
    return trace


def _set_disposition(trace: FullTurnTrace, stage: str, disposition: str) -> None:
    trace.metadata["stage_dispositions"][stage] = disposition


def replay_cognitive_front_half(
    replay_input: CognitiveReplayInput,
) -> CognitiveSnapshot:
    """Replay the cognitive front half from a replay input.

    This function:
      - Never calls a provider.
      - Never records a turn.
      - Never accesses session state.
      - Returns only a typed CognitiveSnapshot.

    Raises ValueError if mapping versions are stale.
    """
    replay_input.validate()

    user_text = replay_input.user_text
    active_comm_state_id = replay_input.communication_state_id
    current_comm_state_id = replay_input.current_communication_state_id
    comm_state_turns = replay_input.communication_state_turns
    state = _select_state(replay_input.state_id)
    mode = _select_mode(replay_input.mode_id)

    trace = _build_replay_trace()

    # ── observation ─────────────────────────────────────────────────
    observation = ObservationPacket(
        hound_bitfield=HoundBitfield(),
    )
    _set_disposition(trace, "packet", "executed")

    # ── threat hounds ───────────────────────────────────────────────
    threat_results = ThreatHoundSuite().run(observation, user_text)
    _set_disposition(trace, "threat_hounds", "executed")

    # ── perception hounds ───────────────────────────────────────────
    perception_results = PerceptionHoundSuite().run(observation, user_text)
    _set_disposition(trace, "perception_hounds", "executed")

    # ── reason hounds ───────────────────────────────────────────────
    reason_results = ReasonHoundSuite().run(observation, user_text)
    _set_disposition(trace, "reason_hounds", "executed")

    # ── recall hounds ───────────────────────────────────────────────
    recall_results = RecallHoundSuite().run(observation, user_text)
    _set_disposition(trace, "recall_hounds", "executed")

    # ── social hounds ───────────────────────────────────────────────
    social_results = SocialHoundSuite().run(observation, user_text)
    _set_disposition(trace, "social_hounds", "executed")

    # ── reward hounds ───────────────────────────────────────────────
    reward_results = RewardHoundSuite().run(observation, user_text)
    _set_disposition(trace, "reward_hounds", "executed")

    all_results = threat_results + perception_results + reason_results + recall_results + social_results + reward_results

    # ── lords: investigate hound evidence (parallel path to Core) ──
    lord_findings = run_lords(
        all_results,
        packet_id="replay",
        turn_id="replay",
    )
    _set_disposition(trace, "lords", "executed")

    # ── signals ─────────────────────────────────────────────────────
    signal_batch = signal_batch_from_hound_results(all_results)
    _set_disposition(trace, "signals", "executed")

    # ── pressure ────────────────────────────────────────────────────
    pressure_stack = pressure_stack_from_signal_batch(signal_batch)
    _set_disposition(trace, "pressure", "executed")

    # ── whisperers ──────────────────────────────────────────────────
    whisperer_field = build_whisperer_field_from_pressure(pressure_stack)
    _set_disposition(trace, "whisperers", "executed")

    # ── tribunal: pressure verdict ──────────────────────────────────
    pressure_verdict = build_tribunal_verdict_from_pressure(
        stack=pressure_stack,
        whisperers=whisperer_field,
    )
    _set_disposition(trace, "tribunal_pressure", "executed")

    # ── tribunal: authority verdict ─────────────────────────────────
    authority = StateModeAuthority(
        state=state,
        mode=mode,
        authorized=True,
        source="replay",
        confidence=1.0,
        pressure=0.7,
        metadata={"state_id": state.state_id, "mode_id": mode.mode_id},
    )
    tribunal_authority = build_tribunal_authority_from_state(authority)
    authority_verdict = build_tribunal_verdict_from_authority(
        tribunal_authority,
        packet_id="replay",
    )
    _set_disposition(trace, "tribunal_authority", "executed")

    # ── merge ───────────────────────────────────────────────────────
    authority_verdict.selected_state = active_comm_state_id
    if tribunal_authority.member_recommendations:
        tribunal_authority.member_recommendations[0].recommended_state = active_comm_state_id
    for rec in pressure_verdict.authority.member_recommendations:
        authority_verdict.authority.member_recommendations.append(rec)
    authority_verdict.admissible = authority_verdict.admissible or pressure_verdict.admissible
    merged_verdict = authority_verdict
    _set_disposition(trace, "tribunal", "executed")

    # ── transition ──────────────────────────────────────────────────
    transition = evaluate_tribunal_state_change(
        verdict=merged_verdict,
        current_state_id=current_comm_state_id,
        turns_in_current_state=comm_state_turns,
    )
    _set_disposition(trace, "communication", "executed")

    # ── snapshot ────────────────────────────────────────────────────
    snapshot = build_cognitive_snapshot(
        user_text=user_text,
        hound_results=all_results,
        signal_batch=signal_batch,
        pressure_stack=pressure_stack,
        whisperer_field=whisperer_field,
        pressure_verdict=pressure_verdict,
        authority_verdict=authority_verdict,
        merged_verdict=merged_verdict,
        transition=transition,
        lord_findings=lord_findings,
        trace=trace,
        hound_bitfield_value=observation.hound_bitfield.get_value(),
    )
    return snapshot
