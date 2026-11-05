"""
COREdination primitives for ARCHEngine.

Core does not own governance.
Tribunal owns admissibility and authority.
COREdinator receives admissible evidence, state/mode authority, memory/myth/seed
context, and assembles the response seed inside the authorized container.

COREdination happens before TRUST Balancer and before model generation.

These objects are structural only. They do not assemble prompts, call models,
select authority, or execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .chamber import ChamberFrame
from .governance import TribunalVerdict
from .lord_runtime.investigation import LordFindings
from .myth import MeaningPressure
from .seeds import AsyncSeed
from .state_mode import StateModeAuthority
from .whisperers import WhispererField


CORE_VERSION = "0.2.0"


@dataclass(slots=True)
class CoreContext:
    """Context available to COREdinator after governance."""

    context_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    tribunal_verdict: TribunalVerdict | None = None
    state_mode_authority: StateModeAuthority | None = None
    chamber_frame: ChamberFrame | None = None
    whisperer_field: WhispererField | None = None
    meaning_pressure: list[MeaningPressure] = field(default_factory=list)
    lord_findings: LordFindings | None = None
    memory_context: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Core context."""
        return asdict(self)


@dataclass(slots=True)
class ResponseSeed:
    """Seed assembled by COREdinator for downstream cognition routing."""

    seed_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    purpose: str | None = None
    authority_context: dict[str, Any] = field(default_factory=dict)
    evidence_context: dict[str, Any] = field(default_factory=dict)
    meaning_sections: dict[str, dict[str, Any]] = field(default_factory=dict)
    constraints: dict[str, Any] = field(default_factory=dict)
    unresolved: list[str] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable response seed."""
        return asdict(self)


@dataclass(slots=True)
class CoreAssembly:
    """COREdination handoff to TRUST Balancer."""

    assembly_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    context: CoreContext = field(default_factory=CoreContext)
    response_seed: ResponseSeed = field(default_factory=ResponseSeed)
    async_seed_candidates: list[AsyncSeed] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Core Assembly."""
        return asdict(self)


@dataclass(slots=True)
class CoreTrace:
    """Operator-visible COREdination trace."""

    packet_id: str | None = None
    context: CoreContext = field(default_factory=CoreContext)
    assembly: CoreAssembly = field(default_factory=CoreAssembly)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Core trace."""
        return asdict(self)
