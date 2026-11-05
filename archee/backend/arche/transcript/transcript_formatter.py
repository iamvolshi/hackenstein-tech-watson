from __future__ import annotations

from typing import Any


def compact_text(value: str, limit: int = 180) -> str:
    text = " ".join((value or "").split()).strip()
    return text[: limit - 1] + "..." if len(text) > limit else text


def format_turn(turn: dict[str, Any], index: int, compact: bool = False) -> str:
    ts = turn.get("client_ts") or turn.get("ts") or "time unknown"
    elapsed = turn.get("elapsed_since_previous")
    state = turn.get("state") or "unknown"
    mode = turn.get("mode") or "unknown"
    user_text = (turn.get("user") or "").strip()
    assistant_text = (turn.get("assistant") or "").strip()
    if compact:
        user_text = compact_text(user_text, 220)
        assistant_text = compact_text(assistant_text, 220)
    header = f"Turn {index} - {ts} - State {state} - Mode {mode}"
    if elapsed:
        header += f" - elapsed since prior: {elapsed}"
    parts = [header]
    if user_text:
        parts.append(f"User: {user_text}")
    if assistant_text:
        parts.append(f"Resident: {assistant_text}")
    return "\n".join(parts)


def build_transcript(history: list[dict[str, Any]], limit: int = 40, char_limit: int | None = None, compact: bool = False) -> str:
    if not history:
        return "No chat transcript is recorded for this session yet."
    selected = history[-max(1, limit):]
    start_index = len(history) - len(selected) + 1
    blocks = [format_turn(turn, start_index + i, compact=compact) for i, turn in enumerate(selected)]
    text = "\n\n---\n\n".join(blocks)
    if char_limit and len(text) > char_limit:
        return "[Transcript truncated to most recent readable segment.]\n" + text[-char_limit:]
    return text
