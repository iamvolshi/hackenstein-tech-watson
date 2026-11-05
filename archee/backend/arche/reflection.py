"""
Reflection primitives for ARCHEngine.

Reflection owns revisitation. It does not own memory, transcript storage,
retrieval, placement, behavior, archive writes, model calls, or truth.

Reflection compares preserved record, impressions, and myth surfaces so later
systems can rebuild meaning without mutating the original record.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


REFLECTION_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for reflection records."""
    return datetime.now(UTC).isoformat()


class ReflectionSource(str, Enum):
    """Surfaces that may inform reflection."""

    LONG_TERM_STORE = "long_term_store"
    IMPRESSION = "impression"
    MYTH = "myth"
    WORKSPACE = "workspace"
    CONVERSATION = "conversation"


class ReflectionTrigger(str, Enum):
    """Events that may open a reflection chamber."""

    MANUAL = "manual"
    PERIODIC = "periodic"
    DRIFT_CHECK = "drift_check"
    GRAY_AREA = "gray_area"
    MILESTONE = "milestone"
    FAILURE = "failure"
    SUCCESS = "success"


@dataclass(slots=True)
class ReflectionRequest:
    """A request to revisit preserved experience."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    trigger: ReflectionTrigger = ReflectionTrigger.MANUAL
    sources: list[ReflectionSource] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable reflection request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ReflectionCandidate:
    """A possible item for reflection before interpretation."""

    candidate_id: str = field(default_factory=lambda: str(uuid4()))
    source: ReflectionSource = ReflectionSource.LONG_TERM_STORE
    source_id: str | None = None
    content: str = ""
    weight: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable reflection candidate snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ReflectionInsight:
    """A meaning candidate produced by reflection without mutating source material."""

    insight_id: str = field(default_factory=lambda: str(uuid4()))
    content: str = ""
    candidate_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable reflection insight snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ReflectionTrace:
    """Operator-visible revisitation trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request: ReflectionRequest | None = None
    candidates: list[ReflectionCandidate] = field(default_factory=list)
    insights: list[ReflectionInsight] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable reflection trace snapshot."""
        return asdict(self)

    def add_candidate(self, candidate: ReflectionCandidate) -> ReflectionCandidate:
        """Append a reflection candidate without interpreting it."""
        self.candidates.append(candidate)
        return candidate

    def add_insight(self, insight: ReflectionInsight) -> ReflectionInsight:
        """Append a reflection insight without applying it downstream."""
        self.insights.append(insight)
        return insight


@dataclass(slots=True)
class ReflectionSession:
    """Inert revisitation boundary.

    The session records reflection structure only. It does not retrieve source
    material, write memories, update myths, adjust weights, or alter behavior.
    """

    session_id: str = field(default_factory=lambda: str(uuid4()))
    default_sources: list[ReflectionSource] = field(default_factory=lambda: [
        ReflectionSource.LONG_TERM_STORE,
        ReflectionSource.IMPRESSION,
        ReflectionSource.MYTH,
    ])
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable reflection session snapshot."""
        return asdict(self)

    def request(
        self,
        subject: str,
        *,
        trigger: ReflectionTrigger = ReflectionTrigger.MANUAL,
        sources: list[ReflectionSource] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ReflectionRequest:
        """Create a reflection request without executing revisitation."""
        return ReflectionRequest(
            subject=subject,
            trigger=trigger,
            sources=list(sources or self.default_sources),
            metadata=dict(metadata or {}),
        )

    def trace(
        self,
        request: ReflectionRequest,
        *,
        candidates: list[ReflectionCandidate] | None = None,
        insights: list[ReflectionInsight] | None = None,
        notes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ReflectionTrace:
        """Create a reflection trace without executing downstream changes."""
        return ReflectionTrace(
            request=request,
            candidates=list(candidates or []),
            insights=list(insights or []),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )


def create_reflection_request(
    subject: str,
    *,
    trigger: ReflectionTrigger = ReflectionTrigger.MANUAL,
    sources: list[ReflectionSource] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ReflectionRequest:
    """Create an inert reflection request."""
    return ReflectionRequest(
        subject=subject,
        trigger=trigger,
        sources=list(sources or []),
        metadata=dict(metadata or {}),
    )


def create_reflection_candidate(
    content: str,
    *,
    source: ReflectionSource = ReflectionSource.LONG_TERM_STORE,
    source_id: str | None = None,
    weight: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> ReflectionCandidate:
    """Create a possible item for reflection."""
    return ReflectionCandidate(
        source=source,
        source_id=source_id,
        content=content,
        weight=weight,
        metadata=dict(metadata or {}),
    )


def create_reflection_insight(
    content: str,
    *,
    candidate_ids: list[str] | None = None,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> ReflectionInsight:
    """Create a meaning candidate without applying it downstream."""
    return ReflectionInsight(
        content=content,
        candidate_ids=list(candidate_ids or []),
        confidence=confidence,
        metadata=dict(metadata or {}),
    )


def create_reflection_trace(
    *,
    request: ReflectionRequest | None = None,
    candidates: list[ReflectionCandidate] | None = None,
    insights: list[ReflectionInsight] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ReflectionTrace:
    """Create an operator-visible reflection trace."""
    return ReflectionTrace(
        request=request,
        candidates=list(candidates or []),
        insights=list(insights or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )


def create_reflection_session(
    *,
    default_sources: list[ReflectionSource] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ReflectionSession:
    """Create an inert reflection session."""
    session = ReflectionSession(metadata=dict(metadata or {}))
    if default_sources is not None:
        session.default_sources = list(default_sources)
    return session
