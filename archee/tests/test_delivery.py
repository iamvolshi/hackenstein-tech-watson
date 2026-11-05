from backend.arche import (
    DELIVERY_VERSION,
    CandidateResponse,
    DeliveredExpression,
    DeliveryPlan,
    DeliveryTrace,
    create_delivery_trace,
)


def test_delivery_records_are_serializable():
    candidate = CandidateResponse(packet_id="packet-1", content="hello")
    plan = DeliveryPlan(packet_id="packet-1", metadata={"owner": "delivery"})
    expression = DeliveredExpression(
        packet_id="packet-1",
        content="hello",
        delivery_plan=plan,
    )
    trace = DeliveryTrace(
        packet_id="packet-1",
        candidate=candidate,
        plan=plan,
        expression=expression,
        notes=["recorded"],
    )

    assert candidate.as_dict()["content"] == "hello"
    assert plan.as_dict()["metadata"] == {"owner": "delivery"}
    assert expression.as_dict()["delivery_plan"]["packet_id"] == "packet-1"
    assert trace.as_dict()["notes"] == ["recorded"]


def test_create_delivery_trace_runs_no_model_delivery_room_pass():
    trace = create_delivery_trace(
        raw_text="hello",
        packet_id="packet-1",
        request_id="request-1",
        state_id="steady",
        mode_id="conversation",
        metadata={"source": "test"},
    )

    assert trace.packet_id == "packet-1"
    assert trace.candidate.content == "hello"
    assert trace.candidate.metadata["delivery_version"] == DELIVERY_VERSION
    assert trace.plan.packet_id == "packet-1"
    assert trace.plan.metadata == {"delivery_version": DELIVERY_VERSION}
    assert trace.expression.packet_id == "packet-1"
    assert trace.expression.delivery_plan is trace.plan
    assert len(trace.notes) == 3


def test_create_delivery_trace_preserves_expression_gate_action_metadata():
    trace = create_delivery_trace(
        raw_text="careful work",
        packet_id="packet-2",
        request_id="request-2",
        urgency_weight=0.5,
    )

    assert trace.expression.content == trace.plan.expression_gate.text
    assert trace.expression.metadata == {
        "expression_action": trace.plan.expression_gate.action
    }
    assert trace.metadata == {"delivery_version": DELIVERY_VERSION}
