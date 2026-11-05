"""Minimal in-memory session turn record for ARCHEngine.

A ``SessionTurn`` is a small, inert execution trace of one successful engine
provider turn. It records what happened inside a session (message in, response
out, which cartridge/provider) without persistence, summarization, memory
extraction, or any pipeline behavior.

It references the cartridge by id; it does not embed the cartridge descriptor.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class SessionTurn:
    """One recorded successful session turn."""

    index: int
    session_id: str
    cartridge_id: str | None
    user_message: str
    response_content: str | None = None
    provider_model: str | None = None
    packet_id: str | None = None
    request_params: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable turn record."""
        return asdict(self)
