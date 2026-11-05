"""
MetroGnome pacing primitive.

MetroGnome decides how a response should be paced for delivery. It does not
change the content. It controls cadence metadata: speed, chunking, pauses, and
whether a thinking preamble is appropriate.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4


METROGNOME_VERSION = "0.1.0"


@dataclass(slots=True)
class PaceRequest:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    text: str = ""
    state_id: str | None = None
    mode_id: str | None = None
    resource_posture: str = "free_first"
    expected_latency_ms: int | None = None
    urgency_weight: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PaceDecision:
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str | None = None
    pace: str = "normal"
    chunk_size_chars: int = 420
    pause_ms: int = 0
    allow_thinking_preamble: bool = False
    thinking_preamble: str | None = None
    reason: str = "normal delivery"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def choose_pacing(request: PaceRequest) -> PaceDecision:
    """Choose response pacing from state/mode/resource posture."""
    mode = str(request.mode_id or "").strip()
    posture = str(request.resource_posture or "free_first")

    if request.urgency_weight >= 0.9 or mode == "911":
        return PaceDecision(
            request_id=request.request_id,
            pace="immediate",
            chunk_size_chars=700,
            pause_ms=0,
            allow_thinking_preamble=False,
            reason="urgent mode requires immediate delivery",
            metadata={"metrognome_version": METROGNOME_VERSION, **request.metadata},
        )

    if posture in {"paid_escalation_allowed", "emergency_escalation_allowed", "admin_override"} or mode in {"666", "777", "888"}:
        return PaceDecision(
            request_id=request.request_id,
            pace="deliberate",
            chunk_size_chars=520,
            pause_ms=150,
            allow_thinking_preamble=True,
            thinking_preamble="Give me a second. I want to look at this carefully.",
            reason="higher cognition route benefits from visible thinking cue",
            metadata={"metrognome_version": METROGNOME_VERSION, **request.metadata},
        )

    if mode in {"111", "555"}:
        return PaceDecision(
            request_id=request.request_id,
            pace="warm",
            chunk_size_chars=380,
            pause_ms=120,
            allow_thinking_preamble=False,
            reason="companion/caregiver mode uses warmer pacing",
            metadata={"metrognome_version": METROGNOME_VERSION, **request.metadata},
        )

    return PaceDecision(
        request_id=request.request_id,
        pace="normal",
        chunk_size_chars=420,
        pause_ms=0,
        allow_thinking_preamble=False,
        reason="default pacing selected",
        metadata={"metrognome_version": METROGNOME_VERSION, **request.metadata},
    )
