"""Delivery thought primitive."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from ..delivery_policy import DeliveryPolicy, build_delivery_policy
from .beat import DeliveryBeat


@dataclass(slots=True)
class DeliveryThought:
    thought_id: str = field(default_factory=lambda: str(uuid4()))
    source_packet_id: str | None = None
    raw_text: str = ""
    shaped_text: str = ""
    beats: list[DeliveryBeat] = field(default_factory=list)
    policy: DeliveryPolicy = field(default_factory=build_delivery_policy)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "thought_id": self.thought_id,
            "source_packet_id": self.source_packet_id,
            "raw_text": self.raw_text,
            "shaped_text": self.shaped_text,
            "beats": [beat.as_dict() for beat in self.beats],
            "policy": self.policy.as_dict(),
            "metadata": self.metadata,
        }
