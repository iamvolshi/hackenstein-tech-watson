"""
Compatibility facade for Delivery Room primitives.

The Delivery Room primitives live in backend.arche.delivery_primitives.
This module preserves the original public import surface.
Do not add new Delivery Room domain logic here.
"""

from __future__ import annotations

from .delivery_primitives import (
    DELIVERY_ROOM_VERSION,
    DeliveryBeat,
    DeliveryReceipt,
    DeliveryRoom,
    DeliveryThought,
    ExpressionCache,
    ExpressionCacheEntry,
    ExpressionGate,
    GateState,
    InterruptionPriority,
    MetroGnome,
    Midwife,
    SidePlate,
    SidePlateEntry,
    split_into_beats,
)

__all__ = [
    "DELIVERY_ROOM_VERSION",
    "GateState",
    "InterruptionPriority",
    "DeliveryBeat",
    "DeliveryThought",
    "ExpressionCacheEntry",
    "SidePlateEntry",
    "DeliveryReceipt",
    "Midwife",
    "MetroGnome",
    "ExpressionGate",
    "ExpressionCache",
    "SidePlate",
    "DeliveryRoom",
    "split_into_beats",
]
