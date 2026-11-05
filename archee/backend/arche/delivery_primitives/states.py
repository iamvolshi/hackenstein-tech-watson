"""Delivery state enums."""

from enum import Enum


class GateState(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    PAUSED = "paused"


class InterruptionPriority(str, Enum):
    MUNDANE = "mundane"
    NORMAL = "normal"
    IMMEDIATE = "immediate"
    EMERGENCY = "emergency"
