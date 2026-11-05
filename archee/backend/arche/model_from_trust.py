"""Build model-layer structures from TRUST Balancer output."""

from __future__ import annotations

from .model import ModelRequest, ModelTrace
from .trust_balancer import TrustBalanceTrace


def build_model_request_from_trust(trace: TrustBalanceTrace) -> ModelRequest:
    """Build a constrained model request from a TRUST balance trace."""
    return ModelRequest(
        packet_id=trace.packet_id,
        response_seed=None,
        trust_decision=trace.decision,
        route=trace.decision.selected_route,
        constraints={
            "authorized": trace.decision.authorized,
            "reason": trace.decision.reason,
            "route_type": trace.decision.selected_route.route_type,
        },
        status="authorized" if trace.decision.authorized else "blocked",
        metadata={
            **trace.metadata,
            "source": "trust_balance_trace",
            "trust_request_id": trace.request.request_id,
            "trust_decision_id": trace.decision.decision_id,
        },
    )


def build_model_trace_from_trust(trace: TrustBalanceTrace) -> ModelTrace:
    """Build an operator-visible model trace from TRUST output."""
    request = build_model_request_from_trust(trace)
    return ModelTrace(
        packet_id=trace.packet_id,
        request=request,
        notes=["Model request built from TRUST Balancer decision."],
        metadata={
            "source": "trust_balance_trace",
            "trust_decision_id": trace.decision.decision_id,
        },
    )
