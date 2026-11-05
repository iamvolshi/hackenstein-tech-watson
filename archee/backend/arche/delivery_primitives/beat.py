"""Delivery beat primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class DeliveryBeat:
    beat_id: str = field(default_factory=lambda: str(uuid4()))
    text: str = ""
    index: int = 0
    released: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
