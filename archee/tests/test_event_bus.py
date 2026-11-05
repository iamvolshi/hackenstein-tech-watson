from backend.arche.event_bus import EngineEvent, EventBus, EVENT_TYPES


def test_event_bus_publishes_to_matching_subscribers():
    bus = EventBus()
    seen: list[EngineEvent] = []

    subscription = bus.subscribe(
        "archive.lesson_candidate",
        seen.append,
        subscriber_id="trainer",
        stage="archive",
    )
    event = EngineEvent(
        "archive.lesson_candidate",
        source="reflection",
        payload={"lesson": "verify before trust"},
    )

    receipt = bus.publish(event)

    assert subscription.event_type == "archive.lesson_candidate"
    assert seen == [event]
    assert receipt.event_id == event.event_id
    assert receipt.event_type == "archive.lesson_candidate"
    assert receipt.subscriber_count == 1
    assert receipt.delivered_to == ["trainer"]
    assert receipt.errors == []


def test_event_bus_orders_subscribers_by_priority():
    bus = EventBus()
    order: list[str] = []

    bus.subscribe(
        "state.pressure_changed",
        lambda event: order.append("low"),
        subscriber_id="low",
        priority=1,
    )
    bus.subscribe(
        "state.pressure_changed",
        lambda event: order.append("high"),
        subscriber_id="high",
        priority=10,
    )

    receipt = bus.emit("state.pressure_changed", payload={"pressure": 0.7})

    assert order == ["high", "low"]
    assert receipt.delivered_to == ["high", "low"]


def test_event_bus_skips_disabled_subscriptions_without_errors():
    bus = EventBus()
    seen: list[EngineEvent] = []

    subscription = bus.subscribe(
        "trust.route_requested",
        seen.append,
        subscriber_id="trust-balancer",
    )
    subscription.enabled = False

    receipt = bus.emit("trust.route_requested", payload={"route": "local"})

    assert seen == []
    assert receipt.subscriber_count == 0
    assert receipt.delivered_to == []
    assert receipt.errors == []


def test_event_bus_records_handler_failures_as_receipts():
    bus = EventBus()

    def broken_handler(event: EngineEvent) -> None:
        raise RuntimeError("boom")

    bus.subscribe(
        "delivery.rewrite_requested",
        broken_handler,
        subscriber_id="delivery-room",
    )

    receipt = bus.emit("delivery.rewrite_requested")

    assert receipt.subscriber_count == 0
    assert receipt.delivered_to == []
    assert receipt.errors == [
        {
            "subscriber_id": "delivery-room",
            "error": "RuntimeError",
            "message": "boom",
        }
    ]


def test_event_bus_exposes_operator_visible_diagnostics():
    bus = EventBus()
    bus.subscribe(
        "packet.created",
        lambda event: None,
        subscriber_id="sniffer-pack",
        metadata={"purpose": "observe packets"},
    )

    receipt = bus.emit(
        "packet.created",
        packet_id="packet-1",
        source="packet-broker",
        stage="broker",
        payload={"kind": "typed"},
        metadata={"run": "test"},
    )

    events = bus.get_events()
    receipts = bus.get_receipts()
    subscriptions = bus.get_subscriptions()

    assert events[0]["packet_id"] == "packet-1"
    assert events[0]["payload"] == {"kind": "typed"}
    assert receipts[0]["receipt_id"] == receipt.receipt_id
    assert subscriptions[0]["subscriber_id"] == "sniffer-pack"
    assert subscriptions[0]["metadata"] == {"purpose": "observe packets"}


def test_event_types_include_first_infrastructure_signals():
    assert "packet.created" in EVENT_TYPES
    assert "tribunal.vote_cast" in EVENT_TYPES
    assert "trust.route_requested" in EVENT_TYPES
    assert "archive.lesson_candidate" in EVENT_TYPES
