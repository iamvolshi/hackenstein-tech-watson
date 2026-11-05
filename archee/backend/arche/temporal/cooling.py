"""Cooling derivation for the ARCHE Temporal Organ."""

from __future__ import annotations


def derive_cooling(elapsed_seconds: float | None) -> str:
    """Derive relationship/session cooling from elapsed silence."""
    if elapsed_seconds is None:
        return "none"
    hours = max(0.0, elapsed_seconds) / 3600.0
    if hours < 6:
        return "none"
    if hours < 24:
        return "slight"
    if hours < 24 * 7:
        return "moderate"
    if hours < 24 * 30:
        return "strong"
    return "cold"
