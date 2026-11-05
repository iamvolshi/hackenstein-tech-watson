from datetime import UTC, datetime, timedelta

from backend.arche.scheduler import (
    ScheduledTaskKind,
    ScheduledTaskStatus,
    create_scheduled_task,
    create_scheduler,
)


def test_scheduler_registers_task_without_running_it():
    scheduler = create_scheduler(metadata={"mode": "background"})
    task = create_scheduled_task(
        "run reflection later",
        kind=ScheduledTaskKind.REFLECTION,
        owner="reflection",
        payload={"scope": "recent_outcomes"},
    )

    receipt = scheduler.schedule(task)

    assert scheduler.metadata == {"mode": "background"}
    assert scheduler.tasks[task.task_id] is task
    assert receipt.operation == "schedule"
    assert receipt.task_id == task.task_id
    assert receipt.status == ScheduledTaskStatus.PENDING


def test_scheduler_returns_due_tasks_sorted_by_due_time():
    scheduler = create_scheduler()
    check_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    later = create_scheduled_task(
        "later task",
        due_at=(check_at - timedelta(minutes=5)).isoformat(),
    )
    earlier = create_scheduled_task(
        "earlier task",
        due_at=(check_at - timedelta(minutes=10)).isoformat(),
    )
    future = create_scheduled_task(
        "future task",
        due_at=(check_at + timedelta(minutes=10)).isoformat(),
    )

    scheduler.schedule(later)
    scheduler.schedule(earlier)
    scheduler.schedule(future)

    due = scheduler.due_tasks(at=check_at)

    assert due == [earlier, later]


def test_scheduler_claims_due_tasks_without_executing_them():
    scheduler = create_scheduler()
    check_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    task = create_scheduled_task(
        "activate seed",
        kind=ScheduledTaskKind.SEED,
        due_at=(check_at - timedelta(seconds=1)).isoformat(),
        owner="seeds",
        payload={"seed": "USER_WELLBEING_MONITOR"},
    )
    scheduler.schedule(task)

    claims = scheduler.claim_due(
        at=check_at,
        claimed_by="seed-worker",
        metadata={"reason": "due"},
    )

    assert len(claims) == 1
    assert claims[0].task_id == task.task_id
    assert claims[0].claimed_by == "seed-worker"
    assert claims[0].metadata == {"reason": "due"}
    assert task.status == ScheduledTaskStatus.CLAIMED
    assert scheduler.claims == claims


def test_scheduler_claim_due_respects_limit():
    scheduler = create_scheduler()
    check_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    first = create_scheduled_task("first", due_at=(check_at - timedelta(seconds=2)).isoformat())
    second = create_scheduled_task("second", due_at=(check_at - timedelta(seconds=1)).isoformat())
    scheduler.schedule(first)
    scheduler.schedule(second)

    claims = scheduler.claim_due(at=check_at, limit=1)

    assert [claim.task_id for claim in claims] == [first.task_id]
    assert first.status == ScheduledTaskStatus.CLAIMED
    assert second.status == ScheduledTaskStatus.PENDING


def test_scheduler_complete_marks_one_shot_task_completed():
    scheduler = create_scheduler()
    task = create_scheduled_task("diagnostic sweep", kind=ScheduledTaskKind.DIAGNOSTIC)
    scheduler.schedule(task)

    receipt = scheduler.complete(task.task_id, metadata={"observed": True})

    assert task.status == ScheduledTaskStatus.COMPLETED
    assert receipt.operation == "complete"
    assert receipt.status == ScheduledTaskStatus.COMPLETED
    assert receipt.metadata == {"observed": True}


def test_scheduler_complete_reschedules_recurring_task():
    scheduler = create_scheduler()
    due_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    task = create_scheduled_task(
        "dream cycle",
        kind=ScheduledTaskKind.DREAM_CYCLE,
        due_at=due_at.isoformat(),
        interval_seconds=60,
    )
    scheduler.schedule(task)

    receipt = scheduler.complete(task.task_id)

    assert task.status == ScheduledTaskStatus.PENDING
    assert task.due_at == (due_at + timedelta(seconds=60)).isoformat()
    assert receipt.status == ScheduledTaskStatus.PENDING


def test_scheduler_cancel_preserves_task_record():
    scheduler = create_scheduler()
    task = create_scheduled_task("stop stale trainer", kind=ScheduledTaskKind.TRAINER)
    scheduler.schedule(task)

    receipt = scheduler.cancel(task.task_id, reason="stale")

    assert scheduler.tasks[task.task_id] is task
    assert task.status == ScheduledTaskStatus.CANCELLED
    assert receipt.operation == "cancel"
    assert receipt.reason == "stale"


def test_scheduler_records_are_serializable_for_diagnostics():
    scheduler = create_scheduler()
    task = create_scheduled_task(
        "mine patterns",
        kind=ScheduledTaskKind.PATTERN_MINING,
        payload={"window": "overnight"},
    )
    scheduler.schedule(task)
    scheduler.claim_due(claimed_by="pattern-worker")

    assert scheduler.as_dict()["task_count"] == 1
    assert scheduler.get_tasks()[0]["subject"] == "mine patterns"
    assert scheduler.get_claims()[0]["claimed_by"] == "pattern-worker"
    assert scheduler.get_receipts()[0]["operation"] == "schedule"
