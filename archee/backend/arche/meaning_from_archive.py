"""Build meaning structures from archive output."""

from __future__ import annotations

from .archive import ArchiveSnapshot, ArchiveTrace
from .meaning import MeaningRecord, MeaningSource, create_meaning_record


def build_meaning_record_from_archive_snapshot(snapshot: ArchiveSnapshot) -> MeaningRecord:
    """Build a candidate meaning record from an archive snapshot."""
    expression_text = ""
    if snapshot.expression is not None and snapshot.expression.content is not None:
        expression_text = str(snapshot.expression.content)

    observed = snapshot.outcome.observed if snapshot.outcome else {}
    confidence = snapshot.outcome.confidence if snapshot.outcome else 0.0

    return create_meaning_record(
        "delivered_expression",
        statement=expression_text,
        source=MeaningSource.ARCHIVE,
        source_ids=[snapshot.snapshot_id],
        strength=confidence,
        confidence=confidence,
        metadata={
            **snapshot.metadata,
            "archive_source": "archive_snapshot",
            "packet_id": snapshot.packet_id,
            "observed": observed,
        },
    )


def build_meaning_records_from_archive_trace(trace: ArchiveTrace) -> list[MeaningRecord]:
    """Build candidate meaning records from archive snapshots."""
    return [build_meaning_record_from_archive_snapshot(snapshot) for snapshot in trace.snapshots]
