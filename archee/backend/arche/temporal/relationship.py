"""Relationship-age derivation for the ARCHE Temporal Organ."""

from __future__ import annotations

from datetime import datetime


def derive_relationship_stage(first_seen: datetime | None, now: datetime, turn_count: int = 0) -> tuple[str, int]:
    """Return relationship stage and age in days."""
    if not first_seen:
        return "new", 0
    days = max(0, int((now - first_seen).total_seconds() // 86400))
    if turn_count >= 100 or days >= 30:
        return "long-term continuity", days
    if turn_count >= 25 or days >= 7:
        return "established", days
    if turn_count >= 5 or days >= 1:
        return "familiar", days
    return "new acquaintance", days
