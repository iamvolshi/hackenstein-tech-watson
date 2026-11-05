"""Temporal Organ evaluator for ARCHEngine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .clock import elapsed_seconds_since, human_elapsed, now_utc, parse_temporal_datetime
from .cooling import derive_cooling
from .entropy import compute_time_entropy_pressure
from .momentum import derive_momentum
from .relationship import derive_relationship_stage
from .state_bias import suggest_time_state_bias
from .state_drift import apply_temporal_state_drift
from .temporal_packet import TemporalPacket
from .trust import derive_trust


@dataclass(slots=True)
class TemporalOrgan:
    """Evaluate session time into a canonical TemporalPacket."""

    recent_turn_window: int = 6

    def evaluate(
        self,
        session: dict[str, Any],
        history: list[dict[str, Any]] | None = None,
        current_time: datetime | None = None,
        current_zone: str | None = None,
        current_state: str | None = None,
    ) -> TemporalPacket:
        """Return temporal context for ARCHE state, memory, and behavior layers."""
        now = current_time or now_utc()
        turns = history if history is not None else list(session.get("rk_history", []) or [])
        last_turn = turns[-1] if turns else None
        previous = parse_temporal_datetime(last_turn.get("ts") if last_turn else None)
        elapsed = elapsed_seconds_since(previous, now)
        first_seen = parse_temporal_datetime(session.get("first_seen") or session.get("created"))
        prior_turn_count = int(session.get("turn_count") or len(turns))
        cooling = derive_cooling(elapsed)
        momentum = derive_momentum(elapsed, len(turns[-self.recent_turn_window:]))
        relationship_stage, relationship_age_days = derive_relationship_stage(first_seen, now, prior_turn_count)
        trust = derive_trust(session.get("trust", 5), cooling, prior_turn_count)
        entropy = compute_time_entropy_pressure(elapsed, cooling=cooling, momentum=momentum)
        state_bias = suggest_time_state_bias(entropy)
        drift = None
        if current_zone and current_state:
            drift = apply_temporal_state_drift(current_zone, current_state, state_bias, trust=trust, relationship_stage=relationship_stage)
        return TemporalPacket(
            now=now,
            previous_interaction=previous,
            elapsed_seconds=elapsed,
            elapsed_silence=human_elapsed(elapsed),
            momentum=momentum,
            cooling=cooling,
            trust=trust,
            relationship_stage=relationship_stage,
            relationship_age_days=relationship_age_days,
            turn_count=prior_turn_count + 1,
            time_decay=entropy["time_decay"],
            entropy_pressure=entropy["entropy_pressure"],
            entropy_band=entropy["entropy_band"],
            state_bias=state_bias,
            state_drift=drift,
            metadata={"source": "TemporalOrgan", "organ_version": "0.1.0"},
        )
