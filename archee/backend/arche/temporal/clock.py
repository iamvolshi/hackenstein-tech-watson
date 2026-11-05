"""Clock primitives for the ARCHE Temporal Organ."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def now_utc() -> datetime:
    """Return the current UTC time as an aware datetime."""
    return datetime.now(timezone.utc)


def parse_temporal_datetime(value: Any) -> datetime | None:
    """Parse stored ISO timestamps and normalize them to aware UTC datetimes."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def elapsed_seconds_since(previous: datetime | None, current: datetime | None = None) -> float | None:
    """Return elapsed seconds from previous to current, or None when unknown."""
    if previous is None:
        return None
    current_time = current or now_utc()
    return max(0.0, (current_time - previous).total_seconds())


def human_elapsed(delta_seconds: float | None) -> str:
    """Render elapsed silence as a human-readable phrase."""
    if delta_seconds is None:
        return "unknown"
    seconds = max(0, int(delta_seconds))
    if seconds < 60:
        return f"{seconds} seconds"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} minutes"
    hours = minutes // 60
    if hours < 24:
        rem = minutes % 60
        return f"{hours} hours" if rem == 0 else f"{hours} hours {rem} minutes"
    days = hours // 24
    rem_hours = hours % 24
    return f"{days} days" if rem_hours == 0 else f"{days} days {rem_hours} hours"
