"""
Attention surface primitives for ARCHEngine.

AttentionSurface owns selection pressure after meaning, before behavior.

This module records inert attention requests, candidates, selections, and traces.
It does not mutate PaperFocus, change workspace state, execute behavior, retrieve
memory, write archives, call models, or decide truth.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from .meaning import MeaningPressureField


ATTENTION_SURFACE_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for attention surface records."""
    return datetime.now(UTC).isoformat()


class AttentionSurfaceSource(str, Enum):
    """Surfaces that may become attention candidates."""

    MEANING_PRESSURE = "meaning_pressure"
    WORKSPACE = "workspace"
    PAPER_FOCUS = "paper_focus"
    CONVERSATION = "conversation"
    RECALL = "recall"
    REFLECTION = "reflection"


class AttentionSelectionReason(str, Enum):
    """Reasons an attention candidate may be selected."""

    SALIENCE = "salience"
    URGENCY = "urgency"
    TENSION = "tension"
    IMPORTANCE = "importance"
    RISK = "risk"
    CONTINUITY = "continuity"
    MANUAL = "manual"


@dataclass(slots=True)
class AttentionRequest:
    """A request to evaluate what deserves attention."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    pressure_field: MeaningPressureField | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AttentionCandidate:
    """A possible target of attention before selection."""

    candidate_id: str = field(default_factory=lambda: str(uuid4()))
    source: AttentionSurfaceSource = AttentionSurfaceSource.MEANING_PRESSURE
    source_id: str | None = None
    subject: str = ""
    weight: float = 0.0
    reasons: list[AttentionSelectionReason] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention candidate snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AttentionSelection:
    """A selected attention candidate without applying focus or behavior."""

    selection_id: str = field(default_factory=lambda: str(uuid4()))
    candidate: AttentionCandidate | None = None
    reason: AttentionSelectionReason = AttentionSelectionReason.SALIENCE
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention selection snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AttentionSurfaceTrace:
    """Operator-visible attention surface trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request: AttentionRequest | None = None
    candidates: list[AttentionCandidate] = field(default_factory=list)
    selections: list[AttentionSelection] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention trace snapshot."""
        return asdict(self)

    def add_candidate(self, candidate: AttentionCandidate) -> AttentionCandidate:
        """Append an attention candidate without selecting it."""
        self.candidates.append(candidate)
        return candidate

    def add_selection(self, selection: AttentionSelection) -> AttentionSelection:
        """Append a selection without applying it downstream."""
        self.selections.append(selection)
        return selection


@dataclass(slots=True)
class AttentionSurface:
    """Inert attention boundary.

    The surface records attention structure only. It does not mutate PaperFocus,
    WorkingSession, memory, delivery, routing, or behavior.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention surface snapshot."""
        return asdict(self)

    def request(
        self,
        subject: str,
        *,
        pressure_field: MeaningPressureField | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AttentionRequest:
        """Create an attention request without evaluating it."""
        return AttentionRequest(
            subject=subject,
            pressure_field=pressure_field,
            metadata=dict(metadata or {}),
        )

    def trace(
        self,
        request: AttentionRequest,
        *,
        candidates: list[AttentionCandidate] | None = None,
        selections: list[AttentionSelection] | None = None,
        notes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AttentionSurfaceTrace:
        """Create an attention trace without downstream mutation."""
        return AttentionSurfaceTrace(
            request=request,
            candidates=list(candidates or []),
            selections=list(selections or []),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )


def create_attention_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> AttentionSurface:
    """Create an inert attention surface."""
    return AttentionSurface(metadata=dict(metadata or {}))


def create_attention_request(
    subject: str,
    *,
    pressure_field: MeaningPressureField | None = None,
    metadata: dict[str, Any] | None = None,
) -> AttentionRequest:
    """Create an inert attention request."""
    return AttentionRequest(
        subject=subject,
        pressure_field=pressure_field,
        metadata=dict(metadata or {}),
    )


def create_attention_candidate(
    subject: str,
    *,
    source: AttentionSurfaceSource = AttentionSurfaceSource.MEANING_PRESSURE,
    source_id: str | None = None,
    weight: float = 0.0,
    reasons: list[AttentionSelectionReason] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AttentionCandidate:
    """Create a possible attention target."""
    return AttentionCandidate(
        source=source,
        source_id=source_id,
        subject=subject,
        weight=weight,
        reasons=list(reasons or []),
        metadata=dict(metadata or {}),
    )


def create_attention_selection(
    candidate: AttentionCandidate,
    *,
    reason: AttentionSelectionReason = AttentionSelectionReason.SALIENCE,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> AttentionSelection:
    """Create a selected attention candidate without applying focus."""
    return AttentionSelection(
        candidate=candidate,
        reason=reason,
        confidence=confidence,
        metadata=dict(metadata or {}),
    )


def create_attention_surface_trace(
    *,
    request: AttentionRequest | None = None,
    candidates: list[AttentionCandidate] | None = None,
    selections: list[AttentionSelection] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AttentionSurfaceTrace:
    """Create an operator-visible attention trace."""
    return AttentionSurfaceTrace(
        request=request,
        candidates=list(candidates or []),
        selections=list(selections or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )
