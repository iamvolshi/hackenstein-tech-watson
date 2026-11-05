from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SESSION_STARTED = "session.started"
SESSION_ENDED = "session.ended"

PROCESS_STARTED = "process.started"
PROCESS_EXITED = "process.exited"

COMMAND_OBSERVED = "command.observed"
COMMAND_COMPLETED = "command.completed"

OUTPUT_STDOUT = "output.stdout"
OUTPUT_STDERR = "output.stderr"

EXECUTION_WARNING = "execution.warning"
EXECUTION_ERROR = "execution.error"
EXECUTION_INTERRUPTED = "execution.interrupted"

PEEP_OUTPUT_TRUNCATED = "peep.output_truncated"
PEEP_EVENT_DROPPED = "peep.event_dropped"
PEEP_ADAPTER_FAILED = "peep.adapter_failed"


@dataclass(frozen=True, slots=True)
class PeepEvent:
    event_id: str
    event_type: str
    occurred_at: datetime

    source_type: str
    source_id: str

    session_id: str

    sequence: int

    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    schema_version: int = 1


def validate_event(event: PeepEvent) -> None:
    if not event.event_id:
        raise ValueError("event_id must not be empty")
    if not event.event_type:
        raise ValueError("event_type must not be empty")
    if not event.session_id:
        raise ValueError("session_id must not be empty")
    if event.sequence < 0:
        raise ValueError("sequence must be greater than or equal to 0")
    if event.schema_version != 1:
        raise ValueError("schema_version must equal 1")
