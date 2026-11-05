"""
Inert Event Bus scaffold for ARCHEngine.

The Event Bus distributes typed engine events without deciding meaning,
enforcing policy, or executing behavior. It is plumbing, not judgment.

This module is intentionally synchronous and in-memory for the bootstrap phase.
Future implementations may replace the transport with durable queues, pub/sub,
or actor runtimes while preserving the same event shape.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4


EVENT_BUS_VERSION = "0.1.0"

EVENT_TYPES = (
    "packet.created",
    "memory.hit",
    "memory.miss",
    "contradiction.detected",
    "novelty.detected",
    "threat.flagged",
    "social.shift",
    "reward.signal",
    "state.pressure_changed",
    "mode.requested",
    "tribunal.vote_cast",
    "trust.route_requested",
    "delivery.rewrite_requested",
    "archive.lesson_candidate",
)

EventHandler = Callable[["EngineEvent"], Any]


@dataclass(slots=True)
class EngineEvent:
    """Typed event emitted inside ARCHEngine.

    Events carry evidence and routing context. They do not decide what the engine
    should do.
    """

    event_type: str
    event_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    source: str | None = None
    stage: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable engine event."""
        return asdict(self)


@dataclass(slots=True)
class EventSubscription:
    """Subscription record for a module listening to event types."""

    subscriber_id: str
    event_type: str
    stage: str | None = None
    priority: int = 0
    enabled: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable subscription."""
        return asdict(self)


@dataclass(slots=True)
class EventReceipt:
    """Receipt created when an event is published."""

    receipt_id: str = field(default_factory=lambda: str(uuid4()))
    event_id: str | None = None
    event_type: str | None = None
    subscriber_count: int = 0
    delivered_to: list[str] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable event receipt."""
        return asdict(self)


class EventBus:
    """Minimal synchronous event bus.

    This is the bootstrap version. It exists so packet families, sniffers,
    Tribunal, Archive, and future modules can share a stable event shape before
    production transport is chosen.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[tuple[EventSubscription, EventHandler]]] = defaultdict(list)
        self.events: list[EngineEvent] = []
        self.receipts: list[EventReceipt] = []

    def subscribe(
        self,
        event_type: str,
        handler: EventHandler,
        *,
        subscriber_id: str,
        stage: str | None = None,
        priority: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> EventSubscription:
        """Register a handler for one event type."""
        subscription = EventSubscription(
            subscriber_id=subscriber_id,
            event_type=event_type,
            stage=stage,
            priority=priority,
            metadata=metadata or {},
        )
        self._handlers[event_type].append((subscription, handler))
        self._handlers[event_type].sort(key=lambda item: item[0].priority, reverse=True)
        return subscription

    def publish(self, event: EngineEvent) -> EventReceipt:
        """Publish an event to enabled subscribers and return a receipt."""
        self.events.append(event)
        subscriptions = self._handlers.get(event.event_type, [])
        receipt = EventReceipt(event_id=event.event_id, event_type=event.event_type)

        for subscription, handler in subscriptions:
            if not subscription.enabled:
                continue
            try:
                handler(event)
                receipt.delivered_to.append(subscription.subscriber_id)
            except Exception as exc:  # pragma: no cover - safety receipt path
                receipt.errors.append(
                    {
                        "subscriber_id": subscription.subscriber_id,
                        "error": exc.__class__.__name__,
                        "message": str(exc),
                    }
                )

        receipt.subscriber_count = len(receipt.delivered_to)
        self.receipts.append(receipt)
        return receipt

    def emit(
        self,
        event_type: str,
        *,
        packet_id: str | None = None,
        source: str | None = None,
        stage: str | None = None,
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> EventReceipt:
        """Create and publish an EngineEvent in one call."""
        event = EngineEvent(
            event_type=event_type,
            packet_id=packet_id,
            source=source,
            stage=stage,
            payload=payload or {},
            metadata=metadata or {},
        )
        return self.publish(event)

    def get_events(self) -> list[dict[str, Any]]:
        """Return published events for operator-visible diagnostics."""
        return [event.as_dict() for event in self.events]

    def get_receipts(self) -> list[dict[str, Any]]:
        """Return event receipts for operator-visible diagnostics."""
        return [receipt.as_dict() for receipt in self.receipts]

    def get_subscriptions(self) -> list[dict[str, Any]]:
        """Return active subscription records."""
        records: list[dict[str, Any]] = []
        for subscriptions in self._handlers.values():
            records.extend(subscription.as_dict() for subscription, _ in subscriptions)
        return records
