"""Packet trace primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .packet_broker_receipt import PacketBrokerReceipt
from .raw_input import RawInput


@dataclass(slots=True)
class PacketTrace:
    """Operator-visible Packet Broker trace."""

    packet_id: str | None = None
    raw_input: RawInput | None = None
    receipt: PacketBrokerReceipt = field(default_factory=PacketBrokerReceipt)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable packet trace."""
        return asdict(self)
