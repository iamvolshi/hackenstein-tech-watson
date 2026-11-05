"""Runtime-domain models.

The Runtime Domain answers one question:

  "How is the semantic engine executed?"

The Runtime coordinates engine execution. It consumes the frozen ERIE Engine
v1.0 and never changes engine meaning. The Runtime is not part of the semantic
engine — it composes it.

A Runtime represents one active execution environment. It references a Session,
Context, Workflow, Strategy, and Objective. Runtime owns references only —
never copies.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or
runtime-generated randomness. States are semantic — they perform no behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class RuntimeState(StrEnum):
    """Semantic state of a runtime.

    State alone performs no behavior.
    """

    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"


@dataclass(frozen=True)
class RuntimeContext:
    """The active engine composition of a runtime.

    References only — never copies engine objects.
    """

    context_id: str
    session_reference: str = ""
    context_reference: str = ""
    workflow_ids: tuple[str, ...] = ()
    strategy_id: str | None = None
    objective_ids: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.context_id or not str(self.context_id).strip():
            raise ValueError("RuntimeContext.context_id is required.")


@dataclass(frozen=True)
class RuntimeExecution:
    """One execution cycle of a runtime.

    Tracks the current workflow, active objective, current strategy, and
    current decision. No scheduling and no orchestration.
    """

    execution_id: str
    workflow_id: str = ""
    objective_id: str | None = None
    strategy_id: str | None = None
    decision_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.execution_id or not str(self.execution_id).strip():
            raise ValueError("RuntimeExecution.execution_id is required.")


@dataclass(frozen=True)
class RuntimeSnapshot:
    """An immutable capture of runtime state.

    Contains references only — no serialization logic.
    """

    snapshot_id: str
    state: RuntimeState
    context: RuntimeContext
    execution: RuntimeExecution | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.snapshot_id or not str(self.snapshot_id).strip():
            raise ValueError("RuntimeSnapshot.snapshot_id is required.")
        if not isinstance(self.state, RuntimeState):
            raise ValueError(f"RuntimeSnapshot.state is invalid: {self.state!r}.")


@dataclass(frozen=True)
class RuntimeSummary:
    """Immutable, derived summary of a runtime.

    Contains only derived runtime information.
    """

    runtime_id: str = ""
    state: RuntimeState = RuntimeState.INITIALIZING
    active_workflow: str = ""
    active_objective: str | None = None
    active_strategy: str | None = None
    execution_count: int = 0
    snapshot_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.state, RuntimeState):
            raise ValueError(f"RuntimeSummary.state is invalid: {self.state!r}.")
        for name in ("execution_count", "snapshot_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"RuntimeSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class RuntimeIdentity:
    """The deterministic identity bundle for a runtime.

    ``runtime_id`` is derived from the session id + schema version. Never a
    UUID, timestamp, runtime state, or runtime-generated randomness.
    """

    runtime_id: str
    session_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Runtime:
    """A complete, immutable representation of one active execution environment.

    References a Session, Context, Workflow, Strategy, and Objective. The
    Runtime coordinates engine execution — it never changes engine meaning and
    never performs work itself.
    """

    runtime_id: str
    session_id: str
    state: RuntimeState = RuntimeState.INITIALIZING
    context: RuntimeContext = field(default_factory=lambda: RuntimeContext(context_id="runtime_context"))
    executions: tuple[RuntimeExecution, ...] = ()
    snapshots: tuple[RuntimeSnapshot, ...] = ()
    summary: RuntimeSummary = field(default_factory=RuntimeSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.runtime_id


__all__ = [
    "Runtime",
    "RuntimeContext",
    "RuntimeExecution",
    "RuntimeIdentity",
    "RuntimeSnapshot",
    "RuntimeState",
    "RuntimeSummary",
]
