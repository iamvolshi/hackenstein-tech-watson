"""Momentum derivation for the ARCHE Temporal Organ."""

from __future__ import annotations


def derive_momentum(elapsed_seconds: float | None, recent_turns: int = 0) -> str:
    """Derive session momentum from elapsed silence and recent density."""
    if elapsed_seconds is None:
        return "new"
    minutes = max(0.0, elapsed_seconds) / 60.0
    if minutes < 20 and recent_turns >= 3:
        return "high"
    if minutes < 180:
        return "active"
    if minutes < 60 * 24:
        return "settling"
    if minutes < 60 * 24 * 7:
        return "cooling"
    return "dormant"
