"""Continuity handoff packet builder.

This module turns the already-built inert continuity spine into a compact
handoff payload. It does not execute state, call model providers, or persist
storage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .archive import ArchiveTrace
from .chronology import TimelineEntry, timeline_as_prompt_lines
from .core import CoreAssembly
from .delivery import DeliveryTrace
from .meaning import MeaningRecord, MythRecord
from .model import ModelRequest, ModelTrace
from .seeds import SeedTrace
from .state_mode import StateModeAuthority
from .trust_balancer import TrustBalanceTrace


@dataclass(slots=True)
class ContinuityHandoffPacket:
    """Compact continuity payload for downstream consumers."""

    packet_id: str
    state_id: str
    mode_id: str
    authorized: bool
    authority_source: str
    confidence: float
    pressure: float
    core_packet_id: str
    trust_packet_id: str
    model_request_id: str
    model_result_id: str | None
    delivery_text: str
    meaning_ids: list[str]
    myth_ids: list[str]
    seed_ids: list[str]
    seed_archive_packet_id: str
    continuity_path: list[str]
    timeline: tuple[TimelineEntry, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_payload(self) -> dict[str, Any]:
        """Return a serializable payload without mutating the packet."""
        return {
            "packet_id": self.packet_id,
            "state": {
                "state_id": self.state_id,
                "mode_id": self.mode_id,
                "authorized": self.authorized,
                "source": self.authority_source,
                "confidence": self.confidence,
                "pressure": self.pressure,
            },
            "continuity": {
                "core_packet_id": self.core_packet_id,
                "trust_packet_id": self.trust_packet_id,
                "model_request_id": self.model_request_id,
                "model_result_id": self.model_result_id,
                "delivery_text": self.delivery_text,
                "meaning_ids": list(self.meaning_ids),
                "myth_ids": list(self.myth_ids),
                "seed_ids": list(self.seed_ids),
                "seed_archive_packet_id": self.seed_archive_packet_id,
                "path": list(self.continuity_path),
            },
            "chronology": {
                "timeline": [entry.to_dict() for entry in self.timeline],
                "timeline_lines": timeline_as_prompt_lines(self.timeline),
            },
            "metadata": dict(self.metadata),
        }


def _delivery_text(delivery: DeliveryTrace) -> str:
    expression = getattr(delivery, "expression", None)
    if expression is not None:
        content = getattr(expression, "content", None)
        if content:
            return str(content)
    candidate = getattr(delivery, "candidate", None)
    if candidate is not None:
        content = getattr(candidate, "content", None)
        if content:
            return str(content)
    return ""


def build_continuity_handoff_packet(
    *,
    authority: StateModeAuthority,
    core: CoreAssembly,
    trust: TrustBalanceTrace,
    request: ModelRequest,
    model: ModelTrace,
    delivery: DeliveryTrace,
    delivery_archive: ArchiveTrace,
    meanings: list[MeaningRecord],
    myths: list[MythRecord],
    seeds: SeedTrace,
    seed_archive: ArchiveTrace,
    timeline: tuple[TimelineEntry, ...] | list[TimelineEntry] | None = None,
) -> ContinuityHandoffPacket:
    """Build a compact continuity handoff packet from proven spine outputs."""
    packet_id = str(seed_archive.packet_id or delivery.packet_id or core.packet_id)
    model_result_id = delivery.metadata.get("model_result_id") if delivery.metadata else None
    return ContinuityHandoffPacket(
        packet_id=packet_id,
        state_id=authority.state.state_id,
        mode_id=authority.mode.mode_id,
        authorized=authority.authorized,
        authority_source=authority.source,
        confidence=authority.confidence,
        pressure=authority.pressure,
        core_packet_id=core.packet_id,
        trust_packet_id=trust.packet_id,
        model_request_id=request.request_id,
        model_result_id=model_result_id,
        delivery_text=_delivery_text(delivery),
        meaning_ids=[meaning.meaning_id for meaning in meanings],
        myth_ids=[myth.myth_id for myth in myths],
        seed_ids=[seed.seed_id for seed in seeds.seeds],
        seed_archive_packet_id=seed_archive.packet_id,
        continuity_path=[
            "StateModeAuthority",
            "TribunalAuthority",
            "TribunalVerdict",
            "CoreAssembly",
            "TrustBalanceTrace",
            "ModelTrace",
            "DeliveryTrace",
            "ArchiveTrace",
            "MeaningRecord",
            "MythRecord",
            "SeedTrace",
            "ArchiveTrace",
        ],
        timeline=tuple(timeline or ()),
        metadata={
            "source": "continuity_spine",
            "delivery_archive_packet_id": delivery_archive.packet_id,
            "seed_count": len(seeds.seeds),
            "seed_event_count": len(seeds.events),
            "meaning_count": len(meanings),
            "myth_count": len(myths),
            "model_status": getattr(getattr(model, "result", None), "status", None),
        },
    )
