"""Transcript Organ evaluator for ARCHEngine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .transcript_formatter import build_transcript
from .transcript_packet import TranscriptPacket
from .transcript_search import find_relevant_turns, wants_transcript_context
from .transcript_summary import summarize_recent_activity


@dataclass(slots=True)
class TranscriptOrgan:
    """Evaluate a session transcript into a canonical TranscriptPacket."""

    default_turn_limit: int = 40
    prompt_char_limit: int = 10000
    relevant_turn_limit: int = 8

    def evaluate(
        self,
        session: dict[str, Any],
        query: str = "",
        history: list[dict[str, Any]] | None = None,
        force: bool = False,
    ) -> TranscriptPacket:
        turns = history if history is not None else list(session.get("rk_history", []) or [])
        intent = force or wants_transcript_context(query)
        if not intent:
            return TranscriptPacket(
                turn_count=len(turns),
                returned_turns=0,
                intent_detected=False,
                metadata={"source": "TranscriptOrgan", "organ_version": "0.1.0"},
            )
        safe_limit = min(max(1, self.default_turn_limit), max(1, len(turns) or 1))
        transcript = build_transcript(turns, limit=safe_limit, char_limit=self.prompt_char_limit)
        relevant = find_relevant_turns(turns, query, limit=self.relevant_turn_limit)
        summary = summarize_recent_activity(turns)
        earliest = len(turns) - min(safe_limit, len(turns)) + 1 if turns else None
        latest = len(turns) if turns else None
        return TranscriptPacket(
            turn_count=len(turns),
            returned_turns=min(safe_limit, len(turns)),
            transcript_text=transcript,
            summary=summary,
            relevant_turns=relevant,
            earliest_turn=earliest,
            latest_turn=latest,
            intent_detected=True,
            metadata={"source": "TranscriptOrgan", "organ_version": "0.1.0"},
        )
