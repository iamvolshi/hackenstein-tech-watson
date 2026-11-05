"""
Scheduler infrastructure primitives for ARCHEngine.

The scheduler owns delayed and recurring task records for background cognition.

This module records scheduling structure only. It does not decide behavior,
perform cognition, mutate workspace, write archives, call models, or determine
what deserves attention now.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any
from uuid import uuid4


SCHEDULER_VERSION = "0.1.0"


def now_utc() -> datetime:
    """Return an aware UTC datetime for scheduler comparisons."""
    return datetime.now(UTC)


def now_utc_iso() -> str:
    """Return an ISO timestamp for scheduler records."""
    return now_utc().isoformat()


class ScheduledTaskKind(str, Enum):
    """Kinds of background work the scheduler may track."""

    SEED = "seed"
    REFLECTION = "reflection"
    DREAM_CYCLE = "dream_cycle"
    PATTERN_MINING = "pattern_mining"
    TRAINER = "trainer"
    DIAGNOSTIC = "diagnostic"
    CUSTOM = "custom"


class ScheduledTaskStatus(str, Enum):
    """Lifecycle state for scheduled task records."""

    PENDING = "pending"
    DUE = "due"
    CLAIMED = "claimed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(slots=True)
class ScheduledTask:
    """A delayed or recurring unit of background cognition."""

    task_id: str = field(default_factory=lambda: str(uuid4()))
    kind: ScheduledTaskKind = ScheduledTaskKind.CUSTOM
    subject: str = ""
    due_at: str = field(default_factory=now_utc_iso)
    interval_seconds: int | None = None
    owner: str | None = None
    status: ScheduledTaskStatus = ScheduledTaskStatus.PENDING
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable scheduled task snapshot."""
        return asdict(self)

    def is_due(self, *, at: datetime | None = None) -> bool:
        """Return whether this task is due at the supplied UTC time."""
        if self.status not in {ScheduledTaskStatus.PENDING, ScheduledTaskStatus.DUE}:
            return False
        check_at = at or now_utc()
        return datetime.fromisoformat(self.due_at) <= check_at


@dataclass(slots=True)
class SchedulerClaim:
    """Record that a due task was claimed for execution elsewhere."""

    claim_id: str = field(default_factory=lambda: str(uuid4()))
    task_id: str = ""
    claimed_by: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable scheduler claim snapshot."""
        return asdict(self)


@dataclass(slots=True)
class SchedulerReceipt:
    """Operator-visible receipt for scheduler operations."""

    receipt_id: str = field(default_factory=lambda: str(uuid4()))
    operation: str = ""
    task_id: str | None = None
    status: ScheduledTaskStatus | None = None
    reason: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable scheduler receipt snapshot."""
        return asdict(self)


@dataclass(slots=True)
class Scheduler:
    """Inert task scheduler boundary.

    The scheduler identifies due work and records claims. It does not run the
    work itself.
    """

    scheduler_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)
    tasks: dict[str, ScheduledTask] = field(default_factory=dict)
    claims: list[SchedulerClaim] = field(default_factory=list)
    receipts: list[SchedulerReceipt] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable scheduler snapshot."""
        return {
            "scheduler_id": self.scheduler_id,
            "metadata": dict(self.metadata),
            "task_count": len(self.tasks),
            "claim_count": len(self.claims),
            "receipt_count": len(self.receipts),
        }

    def schedule(self, task: ScheduledTask) -> SchedulerReceipt:
        """Register a scheduled task without running it."""
        self.tasks[task.task_id] = task
        receipt = SchedulerReceipt(
            operation="schedule",
            task_id=task.task_id,
            status=task.status,
        )
        self.receipts.append(receipt)
        return receipt

    def due_tasks(self, *, at: datetime | None = None) -> list[ScheduledTask]:
        """Return due tasks sorted by due time."""
        check_at = at or now_utc()
        due = [task for task in self.tasks.values() if task.is_due(at=check_at)]
        due.sort(key=lambda task: task.due_at)
        return due

    def claim_due(
        self,
        *,
        at: datetime | None = None,
        claimed_by: str | None = None,
        limit: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> list[SchedulerClaim]:
        """Claim due tasks for external workers without executing them."""
        due = self.due_tasks(at=at)
        if limit is not None:
            due = due[:limit]

        claims: list[SchedulerClaim] = []
        for task in due:
            task.status = ScheduledTaskStatus.CLAIMED
            claim = SchedulerClaim(
                task_id=task.task_id,
                claimed_by=claimed_by,
                metadata=dict(metadata or {}),
            )
            self.claims.append(claim)
            self.receipts.append(
                SchedulerReceipt(
                    operation="claim",
                    task_id=task.task_id,
                    status=task.status,
                )
            )
            claims.append(claim)
        return claims

    def complete(self, task_id: str, *, metadata: dict[str, Any] | None = None) -> SchedulerReceipt:
        """Mark a task completed and reschedule recurring tasks when needed."""
        task = self.tasks[task_id]
        if task.interval_seconds is None:
            task.status = ScheduledTaskStatus.COMPLETED
        else:
            task.status = ScheduledTaskStatus.PENDING
            task.due_at = (
                datetime.fromisoformat(task.due_at) + timedelta(seconds=task.interval_seconds)
            ).isoformat()

        receipt = SchedulerReceipt(
            operation="complete",
            task_id=task.task_id,
            status=task.status,
            metadata=dict(metadata or {}),
        )
        self.receipts.append(receipt)
        return receipt

    def cancel(self, task_id: str, *, reason: str | None = None) -> SchedulerReceipt:
        """Cancel a scheduled task without deleting its record."""
        task = self.tasks[task_id]
        task.status = ScheduledTaskStatus.CANCELLED
        receipt = SchedulerReceipt(
            operation="cancel",
            task_id=task.task_id,
            status=task.status,
            reason=reason,
        )
        self.receipts.append(receipt)
        return receipt

    def get_tasks(self) -> list[dict[str, Any]]:
        """Return scheduled tasks for operator-visible diagnostics."""
        return [task.as_dict() for task in self.tasks.values()]

    def get_claims(self) -> list[dict[str, Any]]:
        """Return scheduler claims for operator-visible diagnostics."""
        return [claim.as_dict() for claim in self.claims]

    def get_receipts(self) -> list[dict[str, Any]]:
        """Return scheduler receipts for operator-visible diagnostics."""
        return [receipt.as_dict() for receipt in self.receipts]


def create_scheduler(*, metadata: dict[str, Any] | None = None) -> Scheduler:
    """Create an inert scheduler surface."""
    return Scheduler(metadata=dict(metadata or {}))


def create_scheduled_task(
    subject: str,
    *,
    kind: ScheduledTaskKind = ScheduledTaskKind.CUSTOM,
    due_at: str | None = None,
    delay_seconds: int | None = None,
    interval_seconds: int | None = None,
    owner: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ScheduledTask:
    """Create a scheduled task record without registering or executing it."""
    if due_at is None:
        base = now_utc()
        if delay_seconds is not None:
            base = base + timedelta(seconds=delay_seconds)
        due_at = base.isoformat()

    return ScheduledTask(
        kind=kind,
        subject=subject,
        due_at=due_at,
        interval_seconds=interval_seconds,
        owner=owner,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )
