"""Time-based entropy pressure for the ARCHE Temporal Organ."""

from __future__ import annotations

from typing import Any


def compute_time_decay(elapsed_seconds: float | None) -> float:
    """Return normalized decay pressure from elapsed silence."""
    if elapsed_seconds is None:
        return 0.0
    hours = max(0.0, elapsed_seconds) / 3600.0
    if hours < 1:
        return 0.0
    if hours < 6:
        return 0.05
    if hours < 24:
        return 0.12
    if hours < 24 * 3:
        return 0.22
    if hours < 24 * 7:
        return 0.35
    if hours < 24 * 30:
        return 0.55
    if hours < 24 * 90:
        return 0.75
    return 0.9


def compute_time_entropy_pressure(elapsed_seconds: float | None, cooling: str = "none", momentum: str = "active") -> dict[str, Any]:
    """Convert elapsed silence into explicit entropy pressure."""
    decay = compute_time_decay(elapsed_seconds)
    cooling_boost = {"none": 0.0, "slight": 0.05, "moderate": 0.15, "strong": 0.30, "cold": 0.45}.get(cooling, 0.0)
    momentum_offset = {"high": -0.08, "active": -0.03, "settling": 0.04, "cooling": 0.12, "dormant": 0.25, "new": 0.0}.get(momentum, 0.0)
    pressure = max(0.0, min(1.0, decay + cooling_boost + momentum_offset))
    if pressure < 0.10:
        band = "stable"
    elif pressure < 0.25:
        band = "light_decay"
    elif pressure < 0.50:
        band = "noticeable_decay"
    elif pressure < 0.75:
        band = "strong_decay"
    else:
        band = "dormant_decay"
    return {"time_decay": round(decay, 3), "entropy_pressure": round(pressure, 3), "entropy_band": band}
