"""Time-driven state drift for the ARCHE Temporal Organ."""

from __future__ import annotations


def apply_temporal_state_drift(zone: str, state: str, state_bias: str | None, trust: int = 5, relationship_stage: str = "new") -> tuple[str, str]:
    """Apply soft temporal drift without overriding urgent threat states.

    Long-term continuity resists cold-start amnesia. New or weak ties drift more
    cautiously after long silence.
    """
    bias = state_bias or "maintain"
    if bias == "maintain":
        return zone, state
    if bias == "soften":
        if zone == "engaged" and state == "Focused":
            return "engaged", "Warm"
        if zone == "mobilized" and state == "Guarded":
            return "engaged", "Focused"
        return zone, state
    if bias == "reorient":
        if zone == "engaged":
            return "engaged", "Warm"
        if zone == "mobilized" and state != "Avoidant":
            return "engaged", "Focused"
        if zone == "immobilized" and state == "Shutdown":
            return "immobilized", "Retreating"
        return zone, state
    if bias == "reacquaint":
        if relationship_stage == "long-term continuity" and trust >= 7:
            return "engaged", "Warm"
        if zone == "mobilized" and state == "Avoidant":
            return zone, state
        return "immobilized", "Retreating"
    return zone, state
