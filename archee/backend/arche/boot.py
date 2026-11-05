"""
Inert boot scaffold for ARCHEngine.

The boot scaffold creates the validated architecture manifest, runtime governance,
and no-op packet/turn trace snapshots. It does not run the behavioral pipeline.

This is the Phase 1 completion boundary: the machine can prove its shape without
thinking yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .boot_validation import BootValidationReport, validate_manifest
from .manifest import ArchitectureManifest, default_architecture_manifest
from .packet import EnginePacket, PacketBrokerReceipt, PacketTrace, RawInput
from .runtime_governance import RuntimeGovernance
from .turn_trace import FullTurnTrace


BOOT_SCAFFOLD_VERSION = "0.1.0"


@dataclass(slots=True)
class BootSnapshot:
    """Inert boot snapshot for operator-visible diagnostics."""

    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    manifest: ArchitectureManifest = field(default_factory=default_architecture_manifest)
    validation: BootValidationReport = field(default_factory=validate_manifest)
    governance: RuntimeGovernance = field(default_factory=RuntimeGovernance)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable boot snapshot."""
        return asdict(self)


@dataclass(slots=True)
class NoOpTurnSnapshot:
    """No-op packet and trace snapshot.

    This proves the scaffold can create packet identity and a full turn trace
    without running sniffers, judgment, Tribunal, Core, TRUST, model, or delivery.
    """

    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    raw_input: RawInput = field(default_factory=RawInput)
    packet: EnginePacket = field(default_factory=EnginePacket)
    receipt: PacketBrokerReceipt = field(default_factory=PacketBrokerReceipt)
    trace: FullTurnTrace = field(default_factory=FullTurnTrace)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable no-op turn snapshot."""
        return asdict(self)


def create_boot_snapshot() -> BootSnapshot:
    """Create an inert boot snapshot from the default architecture manifest."""
    manifest = default_architecture_manifest()
    validation = validate_manifest(manifest)
    return BootSnapshot(manifest=manifest, validation=validation)


def create_noop_turn_snapshot(content: Any = None, origin: str = "user_text") -> NoOpTurnSnapshot:
    """Create a no-op packet and full turn trace snapshot."""
    raw_input = RawInput(origin=origin, content=content)
    packet = EnginePacket(input_id=raw_input.input_id, origin=origin, payload=content)
    receipt = PacketBrokerReceipt(raw_input=raw_input, packet=packet)
    trace = FullTurnTrace(packet_id=packet.packet_id)
    trace.packet_id = packet.packet_id
    trace.packet = PacketTrace(packet_id=packet.packet_id, raw_input=raw_input, receipt=receipt)
    return NoOpTurnSnapshot(raw_input=raw_input, packet=packet, receipt=receipt, trace=trace)
