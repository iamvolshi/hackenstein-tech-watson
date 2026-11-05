"""Observation primitives for ARCHEngine.

This package is the code home for the MDSA-facing attention surface:
sniffer events, sniffer reports, triage decisions, and attention traces.
"""

from .version import ATTENTION_VERSION
from .detected_event import DetectedEvent
from .sniffer_report import SnifferReport
from .triage_decision import TriageDecision
from .attention_trace import AttentionTrace

__all__ = [
    "ATTENTION_VERSION",
    "DetectedEvent",
    "SnifferReport",
    "TriageDecision",
    "AttentionTrace",
]
