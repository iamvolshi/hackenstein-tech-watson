"""Trust pressure primitive for the ARCHE Temporal Organ."""

from __future__ import annotations


def derive_trust(previous_trust: int | float | None, cooling: str, turn_count: int = 0) -> int:
    """Derive a conservative trust score from prior trust, cooling, and continuity."""
    trust = max(0, min(10, int(previous_trust if previous_trust is not None else 5)))
    if turn_count >= 25 and cooling in {"none", "slight"}:
        trust += 1
    if cooling == "strong":
        trust -= 1
    if cooling == "cold":
        trust -= 2
    return max(0, min(10, trust))
