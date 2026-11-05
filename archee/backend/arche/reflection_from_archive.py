"""Build reflection structures from archive output."""

from __future__ import annotations

from .archive import ArchiveSnapshot, ArchiveTrace
from .reflection import (
    ReflectionCandidate,
    ReflectionRequest,
    ReflectionSource,
    ReflectionTrace,
    create_reflection_candidate,
    create_reflection_request,
    create_reflection_trace,
)


def reflection_candidate_from_archive_snapshot(snapshot: ArchiveSnapshot) -> ReflectionCandidate:
    """Build an inert reflection candidate from one archive snapshot."""
    content = ""
    if snapshot.expression is not None and snapshot.expression.content is not None:
        content = str(snapshot.expression.content)
    elif snapshot.outcome is not None:
        content = str(snapshot.outcome.observed or snapshot.outcome.expected)

    confidence = snapshot.outcome.confidence if snapshot.outcome is not None else 0.0

    return create_reflection_candidate(
        content,
        source=ReflectionSource.LONG_TERM_STORE,
        source_id=snapshot.snapshot_id,
        weight=confidence,
        metadata={
            **snapshot.metadata,
            "archive_source": "archive_snapshot",
            "packet_id": snapshot.packet_id,
        },
    )


def reflection_request_from_archive_trace(trace: ArchiveTrace, *, subject: str | None = None) -> ReflectionRequest:
    """Build an inert reflection request from one archive trace."""
    return create_reflection_request(
        subject or f"archive_trace:{trace.packet_id or 'unknown'}",
        sources=[ReflectionSource.LONG_TERM_STORE],
        metadata={
            **trace.metadata,
            "archive_source": "archive_trace",
            "packet_id": trace.packet_id,
        },
    )


def reflection_trace_from_archive_trace(trace: ArchiveTrace) -> ReflectionTrace:
    """Build an operator-visible reflection trace from archive snapshots."""
    request = reflection_request_from_archive_trace(trace)
    candidates = [reflection_candidate_from_archive_snapshot(snapshot) for snapshot in trace.snapshots]
    return create_reflection_trace(
        request=request,
        candidates=candidates,
        notes=["archive_trace_reflection_candidates"],
        metadata={
            **trace.metadata,
            "archive_source": "archive_trace",
            "packet_id": trace.packet_id,
        },
    )
