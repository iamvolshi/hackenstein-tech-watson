"""Transcript intent detection and lightweight search for ARCHEngine."""

from __future__ import annotations

import re
from typing import Any

TRANSCRIPT_INTENT_RE = re.compile(
    r"\b(transcript|chat history|conversation history|what (?:did|were) we|what have we|recap|summari[sz]e (?:this|our)|previous messages?|earlier in this chat)\b",
    re.IGNORECASE,
)
TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'\-]{3,}")
STOPWORDS = {"this", "that", "what", "were", "have", "with", "from", "about", "your", "their", "there", "here", "previous", "message", "messages", "chat", "history", "transcript", "summarize", "summary", "recap"}


def wants_transcript_context(message: str) -> bool:
    return bool(TRANSCRIPT_INTENT_RE.search(message or ""))


def query_terms(query: str) -> set[str]:
    terms: set[str] = set()
    for match in TOKEN_RE.finditer(query or ""):
        token = match.group(0).lower().rstrip("'s").rstrip("'")
        if token not in STOPWORDS:
            terms.add(token)
    return terms


def score_turn(turn: dict[str, Any], terms: set[str]) -> int:
    if not terms:
        return 0
    body = f"{turn.get('user', '')} {turn.get('assistant', '')}".lower()
    return sum(1 for term in terms if term in body)


def find_relevant_turns(history: list[dict[str, Any]], query: str, limit: int = 8) -> list[dict[str, Any]]:
    terms = query_terms(query)
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for index, turn in enumerate(history, start=1):
        score = score_turn(turn, terms)
        if score > 0:
            scored.append((score, index, turn))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [{"index": index, "score": score, "turn": turn} for score, index, turn in scored[:limit]]
