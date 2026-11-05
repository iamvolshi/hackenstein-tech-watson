"""
Universal numbered Lord packet contract.

Packets are non-binding perception evidence. They are not user responses,
votes, governance decisions, or Tribunal overrides. The packet intentionally
uses container_id only; display names and role labels are external metadata.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

LordPacketStatus = Literal["pending", "complete", "failed", "noop", "invalid"]


@dataclass(slots=True)
class LordTrainingValue:
    """Review metadata for recursive learning without self-training today."""

    retain_for_review: bool = True
    review_reason: tuple[str, ...] = ()
    possible_future_adapter_signal: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class LordPacket:
    """Base packet returned by a numbered external Lord container."""

    container_id: int
    event_id: str
    status: LordPacketStatus = "complete"
    activation_reason: tuple[str, ...] = ()
    observations: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()
    salience: float = 0.0
    confidence: float = 0.0
    pressure: float = 0.0
    relevant_memory_hooks: tuple[str, ...] = ()
    trim_seen: tuple[str, ...] = ()
    archive_write_suggestions: tuple[str, ...] = ()
    myth_layer_relevance: float = 0.0
    uncertainty: tuple[str, ...] = ()
    non_binding_report: str | None = None
    extensions: dict[str, Any] = field(default_factory=dict)
    training_value: LordTrainingValue = field(default_factory=LordTrainingValue)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_noop_packet(container_id: int, event_id: str, reason: str = "not_activated") -> LordPacket:
    """Return a valid no-op packet for a container that did not need to run."""

    return LordPacket(
        container_id=container_id,
        event_id=event_id,
        status="noop",
        activation_reason=(reason,),
        non_binding_report=None,
        training_value=LordTrainingValue(
            retain_for_review=False,
            review_reason=("noop",),
            possible_future_adapter_signal=False,
        ),
    )
