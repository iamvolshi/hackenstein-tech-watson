"""Build state/mode authority candidates from reflection output."""

from __future__ import annotations

from .reflection import ReflectionTrace
from .state_mode import StateModeAuthority, default_modes, default_states


def build_state_authority_from_reflection(trace: ReflectionTrace) -> StateModeAuthority:
    """Build an inert state/mode authority suggestion from reflection structure."""
    states = {state.state_id: state for state in default_states()}
    modes = {mode.mode_id: mode for mode in default_modes()}

    confidence = 0.0
    if trace.insights:
        confidence = max(insight.confidence for insight in trace.insights)
    elif trace.candidates:
        confidence = max(candidate.weight for candidate in trace.candidates)

    state_id = trace.metadata.get("state_id", "St4")
    mode_id = trace.metadata.get("mode_id", "111")

    return StateModeAuthority(
        state=states.get(state_id, states["St4"]),
        mode=modes.get(mode_id, modes["111"]),
        authorized=False,
        source="reflection_trace",
        confidence=confidence,
        pressure=0.0,
        metadata={
            **trace.metadata,
            "trace_id": trace.trace_id,
            "candidate_count": len(trace.candidates),
            "insight_count": len(trace.insights),
        },
    )


def build_state_authorities_from_reflections(traces: list[ReflectionTrace]) -> list[StateModeAuthority]:
    """Build inert state/mode authority suggestions from reflection traces."""
    return [build_state_authority_from_reflection(trace) for trace in traces]
