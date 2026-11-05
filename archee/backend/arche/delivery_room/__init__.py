"""
Delivery Room primitives for ARCHEngine.

Delivery Room receives model output and prepares it for human-compatible delivery.
It controls presentation, pacing, interruption, partial caching, and final handoff.
"""

from .expression_gate import (
    EXPRESSION_GATE_VERSION,
    ExpressionGateDecision,
    ExpressionGateRequest,
    ExpressionGateState,
    evaluate_expression_gate,
)
from .metrognome import (
    METROGNOME_VERSION,
    PaceDecision,
    PaceRequest,
    choose_pacing,
)
from .midwife import (
    MIDWIFE_VERSION,
    DeliveryEnvelope,
    DeliveryRequest,
    prepare_delivery,
)

__all__ = [
    "DELIVERY_ROOM_VERSION",
    "EXPRESSION_GATE_VERSION",
    "METROGNOME_VERSION",
    "MIDWIFE_VERSION",
    "DeliveryEnvelope",
    "DeliveryRequest",
    "ExpressionGateDecision",
    "ExpressionGateRequest",
    "ExpressionGateState",
    "PaceDecision",
    "PaceRequest",
    "choose_pacing",
    "evaluate_expression_gate",
    "prepare_delivery",
]

DELIVERY_ROOM_VERSION = "0.1.0"
