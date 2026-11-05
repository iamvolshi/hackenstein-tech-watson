"""Build archive structures from delivery output."""

from __future__ import annotations

from .archive import ArchiveSnapshot, ArchiveTrace, OutcomeRecord
from .delivery import DeliveryTrace


def _delivery_archive_metadata(delivery: DeliveryTrace) -> dict:
    """Collect delivery metadata for archive handoff."""
    return {
        **delivery.candidate.metadata,
        **delivery.metadata,
        "source": "delivery_trace",
    }


def build_archive_snapshot_from_delivery(
    delivery: DeliveryTrace,
    *,
    expected: dict | None = None,
    observed: dict | None = None,
    confidence: float = 0.0,
) -> ArchiveSnapshot:
    """Build a structural archive snapshot from a delivered expression."""
    outcome = OutcomeRecord(
        packet_id=delivery.packet_id,
        expected=expected or {},
        observed=observed or {},
        confidence=confidence,
        metadata={"source": "delivery_trace"},
    )
    return ArchiveSnapshot(
        packet_id=delivery.packet_id,
        expression=delivery.expression,
        outcome=outcome,
        metadata=_delivery_archive_metadata(delivery),
    )


def build_archive_trace_from_delivery(delivery: DeliveryTrace) -> ArchiveTrace:
    """Build an operator-visible archive trace from delivery output."""
    snapshot = build_archive_snapshot_from_delivery(delivery)
    return ArchiveTrace(
        packet_id=delivery.packet_id,
        snapshots=[snapshot],
        notes=["Delivery expression captured as archive snapshot."],
        metadata=_delivery_archive_metadata(delivery),
    )
