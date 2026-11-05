"""
Behavior continent primitives for ARCHEngine.

Behavior owns commitment after attention, before execution or delivery.

This module records inert behavior requests, candidates, selections,
commitments, and traces. It does not execute actions, mutate workspace,
write archives, call models, route cognition, deliver expression, or decide
what deserves attention.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from .attention_surface import AttentionSelection


BEHAVIOR_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for behavior-continent records."""
    return datetime.now(UTC).isoformat()


class BehaviorActionKind(str, Enum):
    """Kinds of actions that may become committed behavior."""

    RESPOND = "respond"
    ASK = "ask"
    DEFER = "defer"
    FOCUS_WORKSPACE = "focus_workspace"
    MUTATE_WORKSPACE = "mutate_workspace"
    ROUTE_COGNITION = "route_cognition"
    TRIGGER_RECALL = "trigger_recall"
    TRIGGER_REFLECTION = "trigger_reflection"
    NOOP = "noop"


class BehaviorSelectionReason(str, Enum):
    """Reasons a behavior candidate may be selected."""

    ATTENTION_SELECTION = "attention_selection"
    DUTY = "duty"
    RISK = "risk"
    CONTINUITY = "continuity"
    USER_REQUEST = "user_request"
    POLICY = "policy"
    MANUAL = "manual"


class BehaviorCommitmentStatus(str, Enum):
    """Commitment state before any external execution occurs."""

    PROPOSED = "proposed"
    COMMITTED = "committed"
    BLOCKED = "blocked"
    DEFERRED = "deferred"


@dataclass(slots=True)
class BehaviorRequest:
    """A request to evaluate what action could become real."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    attention_selection: AttentionSelection | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class BehaviorCandidate:
    """A possible action before selection or commitment."""

    candidate_id: str = field(default_factory=lambda: str(uuid4()))
    action_kind: BehaviorActionKind = BehaviorActionKind.NOOP
    subject: str = ""
    target_id: str | None = None
    weight: float = 0.0
    reasons: list[BehaviorSelectionReason] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior candidate snapshot."""
        return asdict(self)


@dataclass(slots=True)
class BehaviorSelection:
    """A selected behavior candidate without executing it."""

    selection_id: str = field(default_factory=lambda: str(uuid4()))
    candidate: BehaviorCandidate | None = None
    reason: BehaviorSelectionReason = BehaviorSelectionReason.ATTENTION_SELECTION
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior selection snapshot."""
        return asdict(self)


@dataclass(slots=True)
class BehaviorCommitment:
    """A committed, blocked, or deferred action before execution."""

    commitment_id: str = field(default_factory=lambda: str(uuid4()))
    selection: BehaviorSelection | None = None
    status: BehaviorCommitmentStatus = BehaviorCommitmentStatus.PROPOSED
    reason: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior commitment snapshot."""
        return asdict(self)


@dataclass(slots=True)
class BehaviorTrace:
    """Operator-visible behavior trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request: BehaviorRequest | None = None
    candidates: list[BehaviorCandidate] = field(default_factory=list)
    selections: list[BehaviorSelection] = field(default_factory=list)
    commitments: list[BehaviorCommitment] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior trace snapshot."""
        return asdict(self)

    def add_candidate(self, candidate: BehaviorCandidate) -> BehaviorCandidate:
        """Append a candidate without selecting it."""
        self.candidates.append(candidate)
        return candidate

    def add_selection(self, selection: BehaviorSelection) -> BehaviorSelection:
        """Append a selection without committing or executing it."""
        self.selections.append(selection)
        return selection

    def add_commitment(self, commitment: BehaviorCommitment) -> BehaviorCommitment:
        """Append a commitment without executing it."""
        self.commitments.append(commitment)
        return commitment


@dataclass(slots=True)
class BehaviorSurface:
    """Inert behavior boundary.

    The surface records commitment structure only. It does not mutate workspace,
    write conversations, deliver text, route models, or execute effects.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable behavior surface snapshot."""
        return asdict(self)

    def request(
        self,
        subject: str,
        *,
        attention_selection: AttentionSelection | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> BehaviorRequest:
        """Create a behavior request without evaluating it."""
        return BehaviorRequest(
            subject=subject,
            attention_selection=attention_selection,
            metadata=dict(metadata or {}),
        )

    def trace(
        self,
        request: BehaviorRequest,
        *,
        candidates: list[BehaviorCandidate] | None = None,
        selections: list[BehaviorSelection] | None = None,
        commitments: list[BehaviorCommitment] | None = None,
        notes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> BehaviorTrace:
        """Create a behavior trace without downstream execution."""
        return BehaviorTrace(
            request=request,
            candidates=list(candidates or []),
            selections=list(selections or []),
            commitments=list(commitments or []),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )


def create_behavior_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> BehaviorSurface:
    """Create an inert behavior surface."""
    return BehaviorSurface(metadata=dict(metadata or {}))


def create_behavior_request(
    subject: str,
    *,
    attention_selection: AttentionSelection | None = None,
    metadata: dict[str, Any] | None = None,
) -> BehaviorRequest:
    """Create an inert behavior request."""
    return BehaviorRequest(
        subject=subject,
        attention_selection=attention_selection,
        metadata=dict(metadata or {}),
    )


def create_behavior_candidate(
    subject: str,
    *,
    action_kind: BehaviorActionKind = BehaviorActionKind.NOOP,
    target_id: str | None = None,
    weight: float = 0.0,
    reasons: list[BehaviorSelectionReason] | None = None,
    metadata: dict[str, Any] | None = None,
) -> BehaviorCandidate:
    """Create a possible committed action."""
    return BehaviorCandidate(
        action_kind=action_kind,
        subject=subject,
        target_id=target_id,
        weight=weight,
        reasons=list(reasons or []),
        metadata=dict(metadata or {}),
    )


def create_behavior_selection(
    candidate: BehaviorCandidate,
    *,
    reason: BehaviorSelectionReason = BehaviorSelectionReason.ATTENTION_SELECTION,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> BehaviorSelection:
    """Create a selected behavior candidate without committing it."""
    return BehaviorSelection(
        candidate=candidate,
        reason=reason,
        confidence=confidence,
        metadata=dict(metadata or {}),
    )


def create_behavior_commitment(
    selection: BehaviorSelection,
    *,
    status: BehaviorCommitmentStatus = BehaviorCommitmentStatus.PROPOSED,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> BehaviorCommitment:
    """Create a behavior commitment without executing it."""
    return BehaviorCommitment(
        selection=selection,
        status=status,
        reason=reason,
        metadata=dict(metadata or {}),
    )


def create_behavior_trace(
    *,
    request: BehaviorRequest | None = None,
    candidates: list[BehaviorCandidate] | None = None,
    selections: list[BehaviorSelection] | None = None,
    commitments: list[BehaviorCommitment] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> BehaviorTrace:
    """Create an operator-visible behavior trace."""
    return BehaviorTrace(
        request=request,
        candidates=list(candidates or []),
        selections=list(selections or []),
        commitments=list(commitments or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )
