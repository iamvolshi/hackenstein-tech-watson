"""Delivery receipt primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .states import GateState


@dataclass(slots=True)
class DeliveryReceipt:
    receipt_id: str = field(default_factory=lambda: str(uuid4()))
    action: str = ""
    thought_id: str | None = None
    released_count: int = 0
    cached_count: int = 0
    sideplate_count: int = 0
    gate_state: GateState = GateState.OPEN
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["gate_state"] = self.gate_state.value
        return data
