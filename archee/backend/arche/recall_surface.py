"""
Recall surface primitives for ARCHEngine.

Recall owns retrieval. It does not own storage, preservation, memory placement,
truth, reasoning, embeddings, archive writes, or model calls.

This surface only records recall requests, candidates, hits, and operator-visible
trace state for later retrieval systems to execute.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


RECALL_SURFACE_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for recall records."""
    return datetime.now(UTC).isoformat()


class RecallSource(str, Enum):
    """Places a recall candidate may come from."""

    EXPRESSION_CACHE = "expression_cache"
    WORKSPACE = "workspace"
    CONVERSATION = "conversation"
    LONG_TERM = "long_term"
    ARK = "ark"
    HIVE = "hive"
    CULTURE = "culture"


@dataclass(slots=True)
class RecallRequest:
    """A request for retrieval candidates."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    query: str = ""
    source_order: list[RecallSource] = field(default_factory=list)
    max_candidates: int = 8
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recall request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class RecallCandidate:
    """Potential retrieval result before selection."""

    candidate_id: str = field(default_factory=lambda: str(uuid4()))
    source: RecallSource = RecallSource.CONVERSATION
    source_id: str | None = None
    content: str = ""
    score: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recall candidate snapshot."""
        return asdict(self)


@dataclass(slots=True)
class RecallHit:
    """Selected retrieval result."""

    hit_id: str = field(default_factory=lambda: str(uuid4()))
    candidate: RecallCandidate | None = None
    used: bool = False
    reason: str | None = None
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recall hit snapshot."""
        return asdict(self)


@dataclass(slots=True)
class RecallTrace:
    """Operator-visible retrieval trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request: RecallRequest | None = None
    candidates: list[RecallCandidate] = field(default_factory=list)
    hits: list[RecallHit] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recall trace snapshot."""
        return asdict(self)

    def add_candidate(self, candidate: RecallCandidate) -> RecallCandidate:
        """Append a candidate without selecting it."""
        self.candidates.append(candidate)
        return candidate

    def add_hit(self, hit: RecallHit) -> RecallHit:
        """Append a selected hit without executing downstream use."""
        self.hits.append(hit)
        return hit


@dataclass(slots=True)
class RecallSurface:
    """Inert retrieval boundary.

    The surface records retrieval structure only. Actual search, ranking,
    embeddings, archive queries, and HIVE queries belong to later systems.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    default_source_order: list[RecallSource] = field(default_factory=lambda: [
        RecallSource.EXPRESSION_CACHE,
        RecallSource.WORKSPACE,
        RecallSource.CONVERSATION,
        RecallSource.LONG_TERM,
        RecallSource.ARK,
        RecallSource.HIVE,
        RecallSource.CULTURE,
    ])
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recall surface snapshot."""
        return asdict(self)

    def request(
        self,
        query: str,
        *,
        source_order: list[RecallSource] | None = None,
        max_candidates: int = 8,
        metadata: dict[str, Any] | None = None,
    ) -> RecallRequest:
        """Create a recall request without executing retrieval."""
        return RecallRequest(
            query=query,
            source_order=list(source_order or self.default_source_order),
            max_candidates=max_candidates,
            metadata=dict(metadata or {}),
        )


def create_recall_request(
    query: str,
    *,
    source_order: list[RecallSource] | None = None,
    max_candidates: int = 8,
    metadata: dict[str, Any] | None = None,
) -> RecallRequest:
    """Create an inert recall request."""
    return RecallRequest(
        query=query,
        source_order=list(source_order or []),
        max_candidates=max_candidates,
        metadata=dict(metadata or {}),
    )


def create_recall_candidate(
    content: str,
    *,
    source: RecallSource = RecallSource.CONVERSATION,
    source_id: str | None = None,
    score: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> RecallCandidate:
    """Create a potential recall result."""
    return RecallCandidate(
        source=source,
        source_id=source_id,
        content=content,
        score=score,
        metadata=dict(metadata or {}),
    )


def create_recall_hit(
    candidate: RecallCandidate,
    *,
    used: bool = False,
    reason: str | None = None,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> RecallHit:
    """Create a selected recall hit."""
    return RecallHit(
        candidate=candidate,
        used=used,
        reason=reason,
        confidence=confidence,
        metadata=dict(metadata or {}),
    )


def create_recall_trace(
    *,
    request: RecallRequest | None = None,
    candidates: list[RecallCandidate] | None = None,
    hits: list[RecallHit] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> RecallTrace:
    """Create an operator-visible recall trace."""
    return RecallTrace(
        request=request,
        candidates=list(candidates or []),
        hits=list(hits or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )


def create_recall_surface(
    *,
    default_source_order: list[RecallSource] | None = None,
    metadata: dict[str, Any] | None = None,
) -> RecallSurface:
    """Create an inert recall surface."""
    surface = RecallSurface(metadata=dict(metadata or {}))
    if default_source_order is not None:
        surface.default_source_order = list(default_source_order)
    return surface
