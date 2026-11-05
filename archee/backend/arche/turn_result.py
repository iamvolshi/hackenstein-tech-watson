"""Canonical turn result envelope for ARCHEngine.

TurnResult is the single return type from the canonical runtime. It carries
the provider response, the full execution trace, and every pipeline handoff.
The HTTP/adapter layer extracts only ``response``; everything else is
available for diagnostics, telemetry, and post-mortem analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .archive import ArchiveSnapshot
from .core import CoreAssembly
from .delivery import DeliveryTrace
from .persona_modulation_trace import PersonaModulationTrace
from .providers.base import ProviderResponse
from .trust_balancer import TrustBalanceTrace
from .turn_trace import FullTurnTrace
from .persona_expression_conformance import PersonaExpressionConformance
from .runtime_provenance import RuntimeLedger


TURN_RESULT_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class TurnEvent:
    """Immutable pipeline event emitted during a turn."""

    event: str
    stage: str | None = None
    packet_id: str | None = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TurnResult:
    """Canonical return envelope from the ARCHEngine runtime.

    The adapter layer (``run_session_turn``) extracts ``response`` for the
    HTTP caller. All other fields are available for diagnostics, tracing,
    telemetry, archive, and future inspection.

    ``bypassed_stages`` lists pipeline stages that were skipped (not
    available / not ready). ``degraded`` is set when any stage produced a
    fallback or error result instead of a full resolution.
    """

    response: ProviderResponse
    trace: FullTurnTrace
    core_assembly: CoreAssembly | None = None
    trust_trace: TrustBalanceTrace | None = None
    delivery_trace: DeliveryTrace | None = None
    archive_snapshot: ArchiveSnapshot | None = None
    persona_modulation_trace: PersonaModulationTrace | None = None
    events: tuple[TurnEvent, ...] = ()
    persona_expression_conformance: PersonaExpressionConformance | None = None
    runtime_ledger: RuntimeLedger | None = None
    degraded: bool = False
    bypassed_stages: tuple[str, ...] = ()
