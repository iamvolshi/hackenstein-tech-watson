"""Initial turn pulse for ARCHEngine.
No behavior. No cognition. No routing.
Simply proves the spine connects."""

from .turn_trace import FullTurnTrace


def create_turn_trace(packet_id: str | None = None) -> FullTurnTrace:
    trace = FullTurnTrace(packet_id=packet_id)
    trace.notes.append("Initial engine pulse created.")
    return trace
