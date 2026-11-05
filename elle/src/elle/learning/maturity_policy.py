"""Pluggable maturity-pressure scheduling policy for the slow path.

Owns "when measured pressure warrants cognition": the policy mapping a
turn's deterministic ``DevelopmentalSignalProfile`` to a yes/no scheduling
decision. Per the established boundary, pressure only *schedules*
cognition — the judgment itself stays with the CognitiveProvider and the
JudgmentStrategy. The exact pressure formula, weights, and thresholds are
deliberate GRAYs: they live in policy implementations, never in the core
(OCME-005, Shape A).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from elle.maturity.signals import DevelopmentalSignalProfile


@runtime_checkable
class MaturityPolicy(Protocol):
    """Decides whether this turn's developmental pressure warrants judgment."""

    def should_schedule_judgment(self, profile: DevelopmentalSignalProfile) -> bool:
        """Return True when the measured profile should trigger cognition."""
        ...
