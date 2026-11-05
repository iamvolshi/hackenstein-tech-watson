"""Build Delivery Room traces from model-layer output."""

from __future__ import annotations

from .delivery import DeliveryTrace, create_delivery_trace
from .model import ModelResult, ModelTrace


def build_delivery_trace_from_model_result(result: ModelResult) -> DeliveryTrace:
    """Build a Delivery trace from a model result candidate response."""
    candidate = result.candidate_response
    trace = create_delivery_trace(
        raw_text=str(candidate.content or ""),
        packet_id=result.packet_id or candidate.packet_id,
        request_id=result.request_id,
        metadata={
            **candidate.metadata,
            **result.metadata,
            "source": "model_result",
            "model_result_id": result.result_id,
        },
    )
    trace.candidate = candidate
    trace.metadata.update(
        {
            "source": "model_result",
            "model_result_id": result.result_id,
            "model_status": result.status,
        }
    )
    return trace


def build_delivery_trace_from_model_trace(trace: ModelTrace) -> DeliveryTrace:
    """Build a Delivery trace from a model trace result."""
    delivery_trace = build_delivery_trace_from_model_result(trace.result)
    delivery_trace.metadata.update(
        {
            "source": "model_trace",
            "model_request_id": trace.request.request_id,
            "model_result_id": trace.result.result_id,
        }
    )
    return delivery_trace
