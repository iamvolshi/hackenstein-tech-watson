"""Worker bootstrap.

Acquire worker.
Check memory.
Teach if needed.
Return ready worker.
"""

from dataclasses import dataclass

from .teaching_packet import TeachingPacket
from .worker_memory import WorkerRegistry


@dataclass(slots=True)
class BootstrapResult:
    worker_id: str
    cartridge_version: str
    teaching_required: bool


def bootstrap_worker(
    *,
    registry: WorkerRegistry,
    worker_id: str,
    packet: TeachingPacket,
) -> BootstrapResult:
    """Prepare a commodity worker for participation in a session."""

    needs_teaching = registry.needs_teaching(
        worker_id,
        packet.cartridge_version,
    )

    if needs_teaching:
        registry.mark_taught(
            worker_id,
            packet.cartridge_version,
        )

    return BootstrapResult(
        worker_id=worker_id,
        cartridge_version=packet.cartridge_version,
        teaching_required=needs_teaching,
    )
