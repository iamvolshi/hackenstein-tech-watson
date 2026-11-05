"""Lightweight transcript summary primitive for ARCHEngine."""

from __future__ import annotations

from typing import Any

from .transcript_formatter import compact_text


def summarize_recent_activity(history: list[dict[str, Any]], limit: int = 8) -> str:
    """Build a compact deterministic summary from recent turns.

    This is not reflection yet. It is a safe synopsis scaffold for the future
    Reflection organ.
    """
    if not history:
        return "No recent transcript activity is recorded."
    selected = history[-max(1, limit):]
    lines: list[str] = []
    for turn in selected:
        user_text = compact_text(turn.get("user", ""), 120)
        state = turn.get("state") or "unknown"
        mode = turn.get("mode") or "unknown"
        if user_text:
            lines.append(f"- User: {user_text} [{state}/{mode}]")
    return "\n".join(lines) if lines else "Recent transcript exists, but no user text was available."
