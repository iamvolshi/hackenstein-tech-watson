from backend.arche.delivery_from_model import (
    build_delivery_trace_from_model_result,
    build_delivery_trace_from_model_trace,
)
from backend.arche.model import ModelResult
from backend.arche.model_from_trust import build_model_request_from_trust, build_model_trace_from_trust
from backend.arche.trust_balancer import (
    CognitionRoute,
    TrustBalanceDecision,
    TrustBalanceRequest,
    TrustBalanceTrace,
)
from backend.arche.delivery import CandidateResponse, DeliveryTrace


def test_trust_trace_builds_model_request():
    request = TrustBalanceRequest(packet_id="packet_model", core_seed={"intent": "reply"})
    decision = TrustBalanceDecision(
        request_id=request.request_id,
        selected_route=CognitionRoute(route_type="remote_free", model_class="free_general"),
        authorized=True,
        reason="Resolved by default",
    )
    trace = TrustBalanceTrace(
        packet_id="packet_model",
        request=request,
        decision=decision,
        metadata={"source": "core_assembly"},
    )

    model_request = build_model_request_from_trust(trace)

    assert model_request.packet_id == "packet_model"
    assert model_request.trust_decision is decision
    assert model_request.route is decision.selected_route
    assert model_request.status == "authorized"
    assert model_request.constraints["authorized"] is True
    assert model_request.constraints["route_type"] == "remote_free"
    assert model_request.metadata["source"] == "trust_balance_trace"
    assert model_request.metadata["trust_request_id"] == request.request_id


def test_trust_trace_builds_model_trace():
    request = TrustBalanceRequest(packet_id="packet_model")
    decision = TrustBalanceDecision(
        request_id=request.request_id,
        selected_route=CognitionRoute(route_type="remote_free"),
        authorized=True,
    )
    trust_trace = TrustBalanceTrace(packet_id="packet_model", request=request, decision=decision)

    model_trace = build_model_trace_from_trust(trust_trace)

    assert model_trace.packet_id == "packet_model"
    assert model_trace.request.packet_id == "packet_model"
    assert model_trace.request.status == "authorized"
    assert model_trace.metadata["source"] == "trust_balance_trace"
    assert model_trace.notes == ["Model request built from TRUST Balancer decision."]


def test_model_result_builds_delivery_trace():
    candidate = CandidateResponse(
        packet_id="packet_model",
        content="Ready for delivery.",
        source="llm",
        metadata={"candidate": "model_output"},
    )
    result = ModelResult(
        request_id="model_request_1",
        packet_id="packet_model",
        candidate_response=candidate,
        status="completed",
        metadata={"model": "completed"},
    )

    delivery_trace = build_delivery_trace_from_model_result(result)

    assert isinstance(delivery_trace, DeliveryTrace)
    assert delivery_trace.packet_id == "packet_model"
    assert delivery_trace.candidate is candidate
    assert delivery_trace.expression.content == "Ready for delivery."
    assert delivery_trace.metadata["source"] == "model_result"
    assert delivery_trace.metadata["model_result_id"] == result.result_id
    assert delivery_trace.metadata["model_status"] == "completed"


def test_model_trace_builds_delivery_trace():
    trust_request = TrustBalanceRequest(packet_id="packet_model")
    trust_decision = TrustBalanceDecision(
        request_id=trust_request.request_id,
        selected_route=CognitionRoute(route_type="remote_free"),
        authorized=True,
    )
    trust_trace = TrustBalanceTrace(
        packet_id="packet_model",
        request=trust_request,
        decision=trust_decision,
    )
    model_trace = build_model_trace_from_trust(trust_trace)
    model_trace.result = ModelResult(
        request_id=model_trace.request.request_id,
        packet_id="packet_model",
        candidate_response=CandidateResponse(packet_id="packet_model", content="Delivered through model trace."),
        status="completed",
    )

    delivery_trace = build_delivery_trace_from_model_trace(model_trace)

    assert delivery_trace.packet_id == "packet_model"
    assert delivery_trace.expression.content == "Delivered through model trace."
    assert delivery_trace.metadata["source"] == "model_trace"
    assert delivery_trace.metadata["model_request_id"] == model_trace.request.request_id
    assert delivery_trace.metadata["model_result_id"] == model_trace.result.result_id
