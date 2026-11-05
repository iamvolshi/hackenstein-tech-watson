"""Trace bridge helpers."""

from __future__ import annotations

from .archive import ArchiveSnapshot, ArchiveTrace
from .seeds import SeedTrace


def snapshot_from_seed_trace(trace: SeedTrace) -> ArchiveSnapshot:
    """Build a compact archive snapshot from a seed trace."""
    return ArchiveSnapshot(
        packet_id=trace.packet_id,
        seed_events=list(trace.events),
        metadata={
            **trace.metadata,
            "source": "seed_trace",
            "seed_count": len(trace.seeds),
            "event_count": len(trace.events),
            "notes": list(trace.notes),
        },
    )


def archive_trace_from_seed_trace(trace: SeedTrace) -> ArchiveTrace:
    """Build a compact archive trace from a seed trace."""
    snapshot = snapshot_from_seed_trace(trace)
    return ArchiveTrace(
        packet_id=trace.packet_id,
        snapshots=[snapshot],
        notes=["seed_trace_archive"],
        metadata={
            **trace.metadata,
            "source": "seed_trace",
            "seed_count": len(trace.seeds),
            "event_count": len(trace.events),
        },
    )
