"""Packet Broker receipt primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .engine_packet import EnginePacket
from .raw_input import RawInput


@dataclass(slots=True)
class PacketBrokerReceipt:
    """Receipt showing how raw input became an engine packet."""

    receipt_id: str = field(default_factory=lambda: str(uuid4()))
    raw_input: RawInput | None = None
    packet: EnginePacket = field(default_factory=EnginePacket)
    accepted: bool = True
    reason: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable packet broker receipt."""
        return asdict(self)
