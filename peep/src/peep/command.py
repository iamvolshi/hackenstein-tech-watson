from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

COMMAND_STATE_CREATED = "created"
COMMAND_STATE_RUNNING = "running"
COMMAND_STATE_COMPLETED = "completed"
COMMAND_STATE_FAILED = "failed"

_VALID_STATES: frozenset[str] = frozenset(
    {
        COMMAND_STATE_CREATED,
        COMMAND_STATE_RUNNING,
        COMMAND_STATE_COMPLETED,
        COMMAND_STATE_FAILED,
    }
)


@dataclass(frozen=True, slots=True)
class PeepCommand:
    command_id: str
    session_id: str
    command_text: str
    created_at: datetime
    state: str
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1


def validate_command(command: PeepCommand) -> None:
    if not command.command_id:
        raise ValueError("command_id must not be empty")
    if not command.session_id:
        raise ValueError("session_id must not be empty")
    if not command.command_text:
        raise ValueError("command_text must not be empty")
    if not command.state:
        raise ValueError("state must not be empty")
    if command.state not in _VALID_STATES:
        raise ValueError("invalid command state")
    if command.schema_version != 1:
        raise ValueError("schema_version must equal 1")


__all__ = [
    "PeepCommand",
    "validate_command",
    "COMMAND_STATE_CREATED",
    "COMMAND_STATE_RUNNING",
    "COMMAND_STATE_COMPLETED",
    "COMMAND_STATE_FAILED",
]
