"""
Full turn trace primitives for ARCHEngine.

A turn trace is the operator-visible spine for one engine-facing moment.
It lets Packet, Language, Attention, Judgment, Pressure, Whisperers, Tribunal,
Core, TRUST Balancer, Model, Delivery, Archive, Myth, and Seeds reference the
same packet without executing behavior.

This is for future guts view, runtime console, diagnostics, and post-action
monitoring.

These objects are structural only. They do not run the pipeline, calculate,
enforce, call models, or execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .archive import ArchiveTrace
from .attention import AttentionTrace
from .core import CoreTrace
from .delivery import DeliveryTrace
from .judgment import JudgmentFrame
from .language import LanguageTrace
from .model import ModelTrace
from .myth import MythInterfaceTrace
from .packet import PacketTrace
from .persona_modulation_trace import PersonaModulationTrace
from .pressure import PressureTrace
from .seeds import SeedTrace
from .trust_balancer import TrustBalanceTrace
from .whisperers import WhispererField


TURN_TRACE_VERSION = "0.1.0"

TURN_TRACE_STAGES = (
    "packet",
    "language",
    "attention",
    "judgment",
    "pressure",
    "whisperers",
    "tribunal",
    "core",
    "trust_balancer",
    "model",
    "delivery",
    "archive",
    "myth",
    "seeds",
)


@dataclass(slots=True)
class TribunalTrace:
    """Operator-visible Tribunal trace placeholder."""

    packet_id: str | None = None
    verdict: dict[str, Any] = field(default_factory=dict)
    authority: dict[str, Any] = field(default_factory=dict)
    excluded: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Tribunal trace."""
        return asdict(self)


@dataclass(slots=True)
class FullTurnTrace:
    """Complete inert trace for one engine-facing turn."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    packet: PacketTrace = field(default_factory=PacketTrace)
    language: LanguageTrace = field(default_factory=LanguageTrace)
    attention: AttentionTrace = field(default_factory=AttentionTrace)
    judgment: JudgmentFrame = field(default_factory=JudgmentFrame)
    pressure: PressureTrace = field(default_factory=PressureTrace)
    whisperers: WhispererField = field(default_factory=WhispererField)
    tribunal: TribunalTrace = field(default_factory=TribunalTrace)
    core: CoreTrace = field(default_factory=CoreTrace)
    trust_balancer: TrustBalanceTrace = field(default_factory=TrustBalanceTrace)
    model: ModelTrace = field(default_factory=ModelTrace)
    delivery: DeliveryTrace = field(default_factory=DeliveryTrace)
    archive: ArchiveTrace = field(default_factory=ArchiveTrace)
    myth: MythInterfaceTrace = field(default_factory=MythInterfaceTrace)
    seeds: SeedTrace = field(default_factory=SeedTrace)
    persona_modulation: PersonaModulationTrace | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable full turn trace."""
        return asdict(self)
