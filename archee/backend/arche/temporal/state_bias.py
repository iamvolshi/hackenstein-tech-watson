"""State-bias derivation for the ARCHE Temporal Organ."""

from __future__ import annotations

from typing import Any


def suggest_time_state_bias(time_pressure: dict[str, Any]) -> str:
    """Return a soft state bias from time pressure alone."""
    band = time_pressure.get("entropy_band")
    if band in {"stable", "light_decay"}:
        return "maintain"
    if band == "noticeable_decay":
        return "soften"
    if band == "strong_decay":
        return "reorient"
    if band == "dormant_decay":
        return "reacquaint"
    return "maintain"
