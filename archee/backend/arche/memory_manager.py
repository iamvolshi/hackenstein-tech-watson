"""Memory Manager scaffold for ARCHEngine.

Salvaged from Brunel and adapted for ARCHEngine.

Recall detects relevance.
Memory Manager owns memory work:
presearch, candidate preparation, compression, context assembly, continuity
synopsis, archive movement, and later durable memory fetch.

This scaffold is deterministic and local-session only. Durable stores, HIVE,
ARK, vector search, and long-term persistence can plug in later.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


MEMORY_MANAGER_VERSION = "0.1.0"

_RECALL_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'\-]{3,}")
_ARCHIVE_CAP = 240
_SYNOPSIS_MAX_ITEMS = 14
_PROMPT_MEMORY_CAP = 10

_RECALL_STOPWORDS = {
    "about", "after", "again", "also", "because", "before", "could", "every",
    "from", "have", "here", "just", "like", "more", "need", "never", "only",
    "really", "should", "something", "still", "that", "their", "them", "then",
    "there", "these", "thing", "things", "this", "those", "want", "what", "when",
    "where", "which", "with", "would", "your",
}

_RECALL_CUES = {
    "remember", "recall", "earlier", "before", "previously", "yesterday",
    "last", "again", "talked", "discussed", "said", "told", "known", "met",
}

_SIGNIFICANT_USER_PATTERNS = (
    re.compile(r"\bremember this\b", re.IGNORECASE),
    re.compile(r"\bdon'?t forget\b", re.IGNORECASE),
    re.compile(r"\bthis matters\b", re.IGNORECASE),
    re.compile(r"\bmy name is\b", re.IGNORECASE),
    re.compile(r"\bi am building\b", re.IGNORECASE),
    re.compile(r"\bi'?m building\b", re.IGNORECASE),
    re.compile(r"\bthe point is\b", re.IGNORECASE),
    re.compile(r"\bthe thesis is\b", re.IGNORECASE),
    re.compile(r"\bwe decided\b", re.IGNORECASE),
    re.compile(r"\blocked\b", re.IGNORECASE),
)


@dataclass(slots=True)
class MemoryCandidate:
    source: str
    text: str
    score: float
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["score"] = round(self.score, 3)
        return data


@dataclass(slots=True)
class PresearchBuffer:
    triggered: bool
    recall_strength: float
    query_terms: list[str]
    candidates: list[MemoryCandidate]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        return {
            "triggered": self.triggered,
            "recall_strength": round(self.recall_strength, 3),
            "query_terms": self.query_terms,
            "candidates": [candidate.as_dict() for candidate in self.candidates],
            "timestamp": self.timestamp,
        }


class MemoryManager:
    """Owns memory preparation for the active turn."""

    def prepare_presearch(
        self,
        *,
        message: str,
        recall_strength: float,
        session: dict[str, Any],
        external_memories: list[str] | None = None,
        max_candidates: int = 5,
    ) -> PresearchBuffer:
        query_terms = extract_recall_terms(message)
        triggered = should_presearch(
            message=message,
            recall_strength=recall_strength,
            query_terms=query_terms,
        )
        if not triggered:
            return PresearchBuffer(False, recall_strength, query_terms, [])

        candidates: list[MemoryCandidate] = []
        continuity = _continuity_candidate(session)
        if continuity:
            candidates.append(continuity)

        candidates.extend(_session_history_candidates(query_terms, session.get("history", []) or session.get("rk_history", []) or []))
        candidates.extend(_archive_candidates(query_terms, session.get("conversation_archive", []) or []))
        candidates.extend(_synopsis_candidates(query_terms, session.get("continuity_synopsis", {}) or {}))
        candidates.extend(_context_page_candidates(query_terms, session))
        candidates.extend(_topic_entropy_candidates(query_terms, session.get("topic_entropy", {}) or {}))
        candidates.extend(_external_memory_candidates(query_terms, external_memories or []))

        ranked = sorted(candidates, key=lambda candidate: candidate.score, reverse=True)[:max_candidates]
        return PresearchBuffer(True, recall_strength, query_terms, ranked)


def extract_recall_terms(text: str) -> list[str]:
    seen: set[str] = set()
    terms: list[str] = []
    for match in _RECALL_TOKEN_RE.finditer(text or ""):
        token = match.group(0).lower().strip("'").rstrip("'s")
        if len(token) < 4 or token in _RECALL_STOPWORDS:
            continue
        if token in seen:
            continue
        seen.add(token)
        terms.append(token)
    return terms[:12]


def should_presearch(*, message: str, recall_strength: float, query_terms: list[str]) -> bool:
    lowered = (message or "").lower()
    cue_hit = any(cue in lowered for cue in _RECALL_CUES)
    return recall_strength >= 0.42 or cue_hit or len(query_terms) >= 3


def update_session_continuity(
    *,
    session: dict[str, Any],
    user_message: str,
    assistant_message: str,
    state: str,
    mode: str,
    flags: list[str],
) -> None:
    """Move compact continuity material into synopsis/archive without bloating live prompt."""
    now = datetime.now(timezone.utc).isoformat()
    session.setdefault("conversation_archive", [])
    session.setdefault("continuity_synopsis", {"items": [], "updated": now})

    archive_entry = {
        "ts": now,
        "user": _clip(user_message, 360),
        "assistant": _clip(assistant_message, 360),
        "state": state,
        "mode": mode,
        "flags": list(flags or []),
        "terms": extract_recall_terms(f"{user_message} {assistant_message}")[:10],
    }
    session["conversation_archive"].append(archive_entry)
    if len(session["conversation_archive"]) > _ARCHIVE_CAP:
        session["conversation_archive"] = session["conversation_archive"][-_ARCHIVE_CAP:]

    items = list((session.get("continuity_synopsis") or {}).get("items", []))
    synopsis_text = _make_synopsis_item(
        user_message=user_message,
        assistant_message=assistant_message,
        state=state,
        mode=mode,
        flags=flags,
    )
    if synopsis_text:
        items = _merge_synopsis_items(items, synopsis_text)

    session["continuity_synopsis"] = {"items": items[-_SYNOPSIS_MAX_ITEMS:], "updated": now}


def assemble_prompt_memory_context(
    *,
    durable_memories: list[str],
    session: dict[str, Any],
    presearch: PresearchBuffer,
    max_items: int = _PROMPT_MEMORY_CAP,
) -> list[str]:
    """Return compact memory lines safe to inject into ResponseSeed prompt ingredients."""
    out: list[str] = []

    synopsis = session.get("continuity_synopsis") or {}
    for item in synopsis.get("items", [])[-5:]:
        _append_unique(out, f"Continuity note: {item}")

    pages = session.get("context_pages", {}) or {}
    for _, page in list(pages.items())[-5:]:
        summary = " | ".join((page.get("summary") or [])[:3])
        if summary:
            _append_unique(out, f"Context page {page.get('name', 'unknown')}: {summary}")

    for memory in durable_memories[-max_items:]:
        _append_unique(out, memory)

    for candidate in presearch.candidates:
        if candidate.source in {"active_cache", "conversation_archive", "continuity_synopsis", "context_pages", "long_term_memory"}:
            _append_unique(out, f"Relevant recall: {candidate.text}")

    return out[-max_items:]


def _continuity_candidate(session: dict[str, Any]) -> MemoryCandidate | None:
    history = session.get("history", []) or session.get("rk_history", []) or []
    if not history:
        return None

    created = session.get("created") or "unknown"
    updated = session.get("updated") or "unknown"
    if isinstance(updated, datetime):
        updated = updated.astimezone(timezone.utc).isoformat()

    first_user = ""
    last_user = ""
    for turn in history:
        if not first_user and turn.get("user"):
            first_user = str(turn.get("user"))[:140]
        if turn.get("user"):
            last_user = str(turn.get("user"))[:140]

    recent_states = [str(t.get("state")) for t in history[-6:] if t.get("state")]
    states = ", ".join(recent_states[-4:]) if recent_states else "unknown"

    text = (
        f"Continuity context: this authenticated session has {len(history)} prior stored turns. "
        f"Session created: {created}. Last updated: {updated}. "
        f"First recorded user seed: {first_user or 'unknown'}. "
        f"Most recent user seed before this turn: {last_user or 'unknown'}. "
        f"Recent states: {states}."
    )
    return MemoryCandidate(
        source="continuity_context",
        text=text[:420],
        score=0.92,
        reason="authenticated session continuity frame",
        metadata={"history_depth": len(history)},
    )


def _session_history_candidates(query_terms: list[str], history: list[dict[str, Any]]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    term_set = set(query_terms)
    if not term_set:
        return candidates

    for idx, turn in enumerate(reversed(history[-20:])):
        text = " ".join([str(turn.get("user", "")), str(turn.get("assistant", ""))]).strip()
        if not text:
            continue
        score = _overlap_score(term_set, text)
        if score <= 0:
            continue
        candidates.append(MemoryCandidate(
            source="active_cache",
            text=text[:260],
            score=score,
            reason="query terms overlapped recent turn cache",
            metadata={"reverse_index": idx},
        ))
    return candidates


def _archive_candidates(query_terms: list[str], archive: list[dict[str, Any]]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    term_set = set(query_terms)
    if not term_set:
        return candidates

    for idx, entry in enumerate(reversed(archive[-_ARCHIVE_CAP:])):
        text = " ".join([
            str(entry.get("user", "")),
            str(entry.get("assistant", "")),
            " ".join(entry.get("terms", []) or []),
        ]).strip()
        score = _overlap_score(term_set, text)
        if score <= 0:
            continue
        snippet = f"Earlier archived turn: user said '{_clip(entry.get('user', ''), 140)}'; response was '{_clip(entry.get('assistant', ''), 140)}'."
        candidates.append(MemoryCandidate(
            source="conversation_archive",
            text=snippet[:320],
            score=max(0.35, score * 0.9),
            reason="query terms overlapped archived transcript",
            metadata={"reverse_index": idx, "ts": entry.get("ts")},
        ))
    return candidates


def _synopsis_candidates(query_terms: list[str], synopsis: dict[str, Any]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    term_set = set(query_terms)
    if not term_set:
        return candidates
    for idx, item in enumerate(synopsis.get("items", []) or []):
        score = _overlap_score(term_set, item)
        if score <= 0:
            continue
        candidates.append(MemoryCandidate(
            source="continuity_synopsis",
            text=str(item)[:260],
            score=max(0.4, score),
            reason="query terms overlapped continuity synopsis",
            metadata={"index": idx},
        ))
    return candidates


def _context_page_candidates(query_terms: list[str], session: dict[str, Any]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    pages = session.get("context_pages", {}) or {}
    term_set = set(query_terms)
    if not term_set:
        return candidates

    for key, page in pages.items():
        summary_items = page.get("summary", []) or []
        links = page.get("links", []) or []
        events = [event.get("event", "") for event in (page.get("events", []) or [])[-5:]]
        combined = " ".join(summary_items + links + events)
        score = _overlap_score(term_set, combined)
        if score <= 0:
            continue
        summary_text = " | ".join(summary_items[:4]) or " | ".join(events[:2])
        candidates.append(MemoryCandidate(
            source="context_pages",
            text=f"{page.get('name', key)}: {summary_text}"[:320],
            score=max(0.45, score),
            reason="query terms overlapped structured context page",
            metadata={"page": key, "type": page.get("type", "general")},
        ))
    return candidates


def _topic_entropy_candidates(query_terms: list[str], entropy: dict[str, Any]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    for term in query_terms:
        entry = entropy.get(term)
        if entry is None:
            continue
        weight = float(entry if isinstance(entry, (int, float)) else entry.get("w", 0.0))
        if weight <= 0:
            continue
        candidates.append(MemoryCandidate(
            source="working_memory",
            text=term,
            score=min(1.0, weight / 5.0),
            reason="term is already weighted in working memory",
            metadata={"weight": weight},
        ))
    return candidates


def _external_memory_candidates(query_terms: list[str], memories: list[str]) -> list[MemoryCandidate]:
    candidates: list[MemoryCandidate] = []
    term_set = set(query_terms)
    if not term_set:
        return candidates
    for idx, memory in enumerate(memories):
        score = _overlap_score(term_set, memory)
        if score <= 0:
            continue
        candidates.append(MemoryCandidate(
            source="long_term_memory",
            text=memory[:260],
            score=score,
            reason="query terms overlapped durable memory",
            metadata={"index": idx},
        ))
    return candidates


def _make_synopsis_item(*, user_message: str, assistant_message: str, state: str, mode: str, flags: list[str]) -> str:
    signal = _clip(user_message, 180)
    important = any(pattern.search(user_message or "") for pattern in _SIGNIFICANT_USER_PATTERNS)
    if not important and flags:
        important = any(flag in {"RECALL", "DISTRESS", "WARMTH", "RESOLUTION", "RELATIONAL", "HOSTILITY"} for flag in flags)
    if not important:
        terms = extract_recall_terms(user_message)
        important = len(terms) >= 4
    if not important:
        return ""
    flag_text = ", ".join(flags or []) or "none"
    return f"User thread: {signal} | response posture: {state}/{mode} | flags: {flag_text}"


def _merge_synopsis_items(items: list[str], new_item: str) -> list[str]:
    new_terms = set(extract_recall_terms(new_item))
    if not new_terms:
        items.append(new_item)
        return items
    for i, old in enumerate(items):
        old_terms = set(extract_recall_terms(old))
        if len(new_terms & old_terms) >= 3:
            items[i] = new_item
            return items
    items.append(new_item)
    return items


def _overlap_score(term_set: set[str], text: str) -> float:
    lowered = (text or "").lower()
    hits = sum(1 for term in term_set if term in lowered)
    if hits == 0:
        return 0.0
    return min(1.0, hits / max(3, len(term_set)))


def _clip(value: Any, limit: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def _append_unique(out: list[str], value: str) -> None:
    clean = _clip(value, 360)
    if not clean:
        return
    lowered = clean.lower()
    if any(existing.lower() == lowered for existing in out):
        return
    out.append(clean)
