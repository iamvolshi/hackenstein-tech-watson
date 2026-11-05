"""
Execution continent primitives for ARCHEngine.

Execution owns effect attempt structure after behavior commitment, before outcome.

This module records inert execution requests, effects, attempts, results, and
traces. It does not perform side effects, mutate workspace, write archives,
deliver expression, call models, or decide what action should be committed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from .behavior import BehaviorCommitment


EXECUTION_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for execution-continent records."""
    return datetime.now(UTC).isoformat()


class EffectKind(str, Enum):
    """Kinds of effects an execution layer may later perform."""

    EMIT_RESPONSE = "emit_response"
    ASK_QUESTION = "ask_question"
    FOCUS_WORKSPACE = "focus_workspace"
    MUTATE_WORKSPACE = "mutate_workspace"
    ROUTE_COGNITION = "route_cognition"
    TRIGGER_RECALL = "trigger_recall"
    TRIGGER_REFLECTION = "trigger_reflection"
    WRITE_ARCHIVE = "write_archive"
    NOOP = "noop"


class ExecutionStatus(str, Enum):
    """Execution state before or after an effect attempt is recorded."""

    PENDING = "pending"
    ATTEMPTED = "attempted"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


@dataclass(slots=True)
class ExecutionRequest:
    """A request to evaluate an already-committed behavior for effects."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    behavior_commitment: BehaviorCommitment | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable execution request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class EffectRecord:
    """A possible effect to attempt after behavior commitment."""

    effect_id: str = field(default_factory=lambda: str(uuid4()))
    kind: EffectKind = EffectKind.NOOP
    subject: str = ""
    target_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable effect snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ExecutionAttempt:
    """An inert record that an effect would be attempted."""

    attempt_id: str = field(default_factory=lambda: str(uuid4()))
    effect: EffectRecord | None = None
    status: ExecutionStatus = ExecutionStatus.PENDING
    reason: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable execution attempt snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ExecutionResult:
    """Observed result of an execution attempt before archive outcome review."""

    result_id: str = field(default_factory=lambda: str(uuid4()))
    attempt: ExecutionAttempt | None = None
    status: ExecutionStatus = ExecutionStatus.PENDING
    observed: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable execution result snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ExecutionTrace:
    """Operator-visible execution trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    request: ExecutionRequest | None = None
    effects: list[EffectRecord] = field(default_factory=list)
    attempts: list[ExecutionAttempt] = field(default_factory=list)
    results: list[ExecutionResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable execution trace snapshot."""
        return asdict(self)

    def add_effect(self, effect: EffectRecord) -> EffectRecord:
        """Append an effect without attempting it."""
        self.effects.append(effect)
        return effect

    def add_attempt(self, attempt: ExecutionAttempt) -> ExecutionAttempt:
        """Append an attempt without performing side effects."""
        self.attempts.append(attempt)
        return attempt

    def add_result(self, result: ExecutionResult) -> ExecutionResult:
        """Append a result without writing outcome records."""
        self.results.append(result)
        return result


@dataclass(slots=True)
class ExecutionSurface:
    """Inert execution boundary.

    The surface records effect attempt structure only. It does not execute the
    effects it records.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable execution surface snapshot."""
        return asdict(self)

    def request(
        self,
        subject: str,
        *,
        behavior_commitment: BehaviorCommitment | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExecutionRequest:
        """Create an execution request without evaluating it."""
        return ExecutionRequest(
            subject=subject,
            behavior_commitment=behavior_commitment,
            metadata=dict(metadata or {}),
        )

    def trace(
        self,
        request: ExecutionRequest,
        *,
        effects: list[EffectRecord] | None = None,
        attempts: list[ExecutionAttempt] | None = None,
        results: list[ExecutionResult] | None = None,
        notes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExecutionTrace:
        """Create an execution trace without downstream effects."""
        return ExecutionTrace(
            request=request,
            effects=list(effects or []),
            attempts=list(attempts or []),
            results=list(results or []),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )


def create_execution_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> ExecutionSurface:
    """Create an inert execution surface."""
    return ExecutionSurface(metadata=dict(metadata or {}))


def create_execution_request(
    subject: str,
    *,
    behavior_commitment: BehaviorCommitment | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExecutionRequest:
    """Create an inert execution request."""
    return ExecutionRequest(
        subject=subject,
        behavior_commitment=behavior_commitment,
        metadata=dict(metadata or {}),
    )


def create_effect_record(
    subject: str,
    *,
    kind: EffectKind = EffectKind.NOOP,
    target_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> EffectRecord:
    """Create an inert effect record."""
    return EffectRecord(
        kind=kind,
        subject=subject,
        target_id=target_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_execution_attempt(
    effect: EffectRecord,
    *,
    status: ExecutionStatus = ExecutionStatus.PENDING,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExecutionAttempt:
    """Create an inert execution attempt record."""
    return ExecutionAttempt(
        effect=effect,
        status=status,
        reason=reason,
        metadata=dict(metadata or {}),
    )


def create_execution_result(
    attempt: ExecutionAttempt,
    *,
    status: ExecutionStatus = ExecutionStatus.PENDING,
    observed: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExecutionResult:
    """Create an inert execution result record."""
    return ExecutionResult(
        attempt=attempt,
        status=status,
        observed=dict(observed or {}),
        metadata=dict(metadata or {}),
    )


def create_execution_trace(
    *,
    request: ExecutionRequest | None = None,
    effects: list[EffectRecord] | None = None,
    attempts: list[ExecutionAttempt] | None = None,
    results: list[ExecutionResult] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExecutionTrace:
    """Create an operator-visible execution trace."""
    return ExecutionTrace(
        request=request,
        effects=list(effects or []),
        attempts=list(attempts or []),
        results=list(results or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )
