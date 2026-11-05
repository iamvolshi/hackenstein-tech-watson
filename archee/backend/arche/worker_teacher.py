"""Worker teacher.

Teach once.
Reinforce occasionally.
Live continuously.
"""

from dataclasses import dataclass

from .teaching_packet import TeachingPacket, TeachingResult
from .worker_memory import WorkerRegistry
from .worker_state import WorkerState


@dataclass(slots=True)
class WorkerTeachingOutcome:
    result: TeachingResult
    state: WorkerState


def teach_worker(
    *,
    registry: WorkerRegistry,
    worker_state: WorkerState,
    packet: TeachingPacket,
) -> WorkerTeachingOutcome:
    """Teach a worker a cartridge version and mark it initialized."""

    worker_memory = registry.get_or_create(worker_state.worker_id)

    worker_memory.mark_cartridge_taught(
        packet.cartridge_version,
    )

    worker_state.mark_initialized(
        (packet.cartridge_version,),
    )

    result = TeachingResult(
        worker_id=worker_state.worker_id,
        cartridge_version=packet.cartridge_version,
        taught=True,
        confidence=1.0,
    )

    return WorkerTeachingOutcome(
        result=result,
        state=worker_state,
    )
