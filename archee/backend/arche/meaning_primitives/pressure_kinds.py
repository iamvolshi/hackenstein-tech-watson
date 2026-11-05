"""Meaning pressure kind enums."""

from __future__ import annotations

from enum import Enum


class MeaningPressureKind(str, Enum):
    """Kinds of pressure that may later influence attention."""

    SALIENCE = "salience"
    URGENCY = "urgency"
    TENSION = "tension"
    IMPORTANCE = "importance"
    DUTY = "duty"
    RISK = "risk"
    OPPORTUNITY = "opportunity"
