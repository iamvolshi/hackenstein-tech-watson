"""Worker refresh policy.

Workers should not be re-taught every turn.
They should be refreshed when evidence says their session participation is stale.
"""

from dataclasses import dataclass
from typing import Literal

from .worker_memory import WorkerMemory
from .worker_state import WorkerState


RefreshReason = Literal[
    "none",
    "missing_cartridge",
    "cartridge_version_changed",
    "worker_stale",
    "context_reset",
    "drift_detected",
    "low_confidence",
]


@dataclass(slots=True)
class RefreshDecision:
    refresh_required: bool
    reason: RefreshReason = "none"


def evaluate_worker_refresh(
    *,
    memory: WorkerMemory,
    state: WorkerState,
    required_cartridge_version: str,
    drift_detected: bool = False,
    low_confidence: bool = False,
    context_reset: bool = False,
) -> RefreshDecision:
    """Decide whether a worker should be refreshed before receiving more work."""

    if not memory.knows_cartridge(required_cartridge_version):
        return RefreshDecision(True, "missing_cartridge")

    if required_cartridge_version not in state.current_cartridge_versions and state.current_cartridge_versions:
        return RefreshDecision(True, "cartridge_version_changed")

    if state.lifecycle in {"stale", "refresh_needed"}:
        return RefreshDecision(True, "worker_stale")

    if context_reset:
        return RefreshDecision(True, "context_reset")

    if drift_detected:
        return RefreshDecision(True, "drift_detected")

    if low_confidence:
        return RefreshDecision(True, "low_confidence")

    return RefreshDecision(False, "none")
