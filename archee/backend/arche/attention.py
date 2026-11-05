"""Compatibility facade for ARCHEngine observation primitives.

The observation/MDSA-facing attention primitives live in
``backend.arche.observation``.

Keep this file as a stable import surface only. Do not add domain logic here.
"""

from __future__ import annotations

from .observation import (
    ATTENTION_VERSION,
    AttentionTrace,
    DetectedEvent,
    SnifferReport,
    TriageDecision,
)

__all__ = [
    "ATTENTION_VERSION",
    "DetectedEvent",
    "SnifferReport",
    "TriageDecision",
    "AttentionTrace",
]
