"""
Replay diagnostics primitives for ARCHEngine.

Replay diagnostics inspect replay traces for repeated visible patterns. They do
not train models, assign meaning, decide behavior, authorize action, mutate
archives, or change replay contents.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from .event_stream import StreamEventKind
from .trainer_replay import ReplayTrace, TrainerReplayRecord


REPLAY_DIAGNOSTICS_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for replay diagnostic records."""
    return datetime.now(UTC).isoformat()


class ReplayDiagnosticKind(str, Enum):
    """Kinds of replay diagnostic patterns."""

    REPEATED_SUBJECT = "repeated_subject"
    REPEATED_SOURCE = "repeated_source"
    REPEATED_KIND = "repeated_kind"
    RECOVERY_NEEDED = "recovery_needed"
    LESSON_CANDIDATE = "lesson_candidate"
    CUSTOM = "custom"


@dataclass(slots=True)
class ReplayDiagnosticRecord:
    """One passive diagnostic finding from replayed records."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    kind: ReplayDiagnosticKind = ReplayDiagnosticKind.CUSTOM
    subject: str = ""
    count: int = 0
    source_ids: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable replay diagnostic record."""
        return asdict(self)


@dataclass(slots=True)
class ReplayDiagnostics:
    """Passive diagnostic surface over replay traces."""

    diagnostics_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable replay diagnostics surface."""
        return asdict(self)

    def inspect(
        self,
        trace: ReplayTrace,
        *,
        repeat_threshold: int = 2,
        metadata: dict[str, Any] | None = None,
    ) -> list[ReplayDiagnosticRecord]:
        """Inspect a replay trace without modifying the trace or deciding behavior."""
        records: list[ReplayDiagnosticRecord] = []
        records.extend(self._repeated_subjects(trace.records, repeat_threshold))
        records.extend(self._repeated_sources(trace.records, repeat_threshold))
        records.extend(self._repeated_kinds(trace.records, repeat_threshold))
        records.extend(self._payload_flags(trace.records, metadata=metadata))
        return records

    def summary(
        self,
        diagnostics: list[ReplayDiagnosticRecord],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Summarize replay diagnostic findings without prescribing action."""
        kinds = Counter(record.kind.value for record in diagnostics)
        return {
            "diagnostic_count": len(diagnostics),
            "kinds": dict(kinds),
            "metadata": {**self.metadata, **dict(metadata or {})},
        }

    def _repeated_subjects(
        self,
        records: list[TrainerReplayRecord],
        repeat_threshold: int,
    ) -> list[ReplayDiagnosticRecord]:
        grouped: dict[str, list[TrainerReplayRecord]] = {}
        for record in records:
            if record.subject:
                grouped.setdefault(record.subject, []).append(record)
        return [
            self._record(
                ReplayDiagnosticKind.REPEATED_SUBJECT,
                subject,
                matches,
                metadata={"threshold": repeat_threshold},
            )
            for subject, matches in grouped.items()
            if len(matches) >= repeat_threshold
        ]

    def _repeated_sources(
        self,
        records: list[TrainerReplayRecord],
        repeat_threshold: int,
    ) -> list[ReplayDiagnosticRecord]:
        grouped: dict[str, list[TrainerReplayRecord]] = {}
        for record in records:
            if record.source:
                grouped.setdefault(record.source, []).append(record)
        return [
            self._record(
                ReplayDiagnosticKind.REPEATED_SOURCE,
                source,
                matches,
                metadata={"threshold": repeat_threshold},
            )
            for source, matches in grouped.items()
            if len(matches) >= repeat_threshold
        ]

    def _repeated_kinds(
        self,
        records: list[TrainerReplayRecord],
        repeat_threshold: int,
    ) -> list[ReplayDiagnosticRecord]:
        grouped: dict[StreamEventKind, list[TrainerReplayRecord]] = {}
        for record in records:
            grouped.setdefault(record.kind, []).append(record)
        return [
            self._record(
                ReplayDiagnosticKind.REPEATED_KIND,
                kind.value,
                matches,
                metadata={"threshold": repeat_threshold},
            )
            for kind, matches in grouped.items()
            if len(matches) >= repeat_threshold
        ]

    def _payload_flags(
        self,
        records: list[TrainerReplayRecord],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> list[ReplayDiagnosticRecord]:
        diagnostics: list[ReplayDiagnosticRecord] = []
        recovery = [record for record in records if bool(record.payload.get("recovery_needed"))]
        lessons = [record for record in records if bool(record.payload.get("lesson_candidate"))]
        if recovery:
            diagnostics.append(
                self._record(
                    ReplayDiagnosticKind.RECOVERY_NEEDED,
                    "recovery_needed",
                    recovery,
                    metadata=metadata,
                )
            )
        if lessons:
            diagnostics.append(
                self._record(
                    ReplayDiagnosticKind.LESSON_CANDIDATE,
                    "lesson_candidate",
                    lessons,
                    metadata=metadata,
                )
            )
        return diagnostics

    @staticmethod
    def _record(
        kind: ReplayDiagnosticKind,
        subject: str,
        matches: list[TrainerReplayRecord],
        *,
        metadata: dict[str, Any] | None = None,
    ) -> ReplayDiagnosticRecord:
        return ReplayDiagnosticRecord(
            kind=kind,
            subject=subject,
            count=len(matches),
            source_ids=[record.event_id for record in matches if record.event_id is not None],
            evidence=[
                {
                    "sequence": record.sequence,
                    "event_id": record.event_id,
                    "kind": record.kind,
                    "subject": record.subject,
                    "source": record.source,
                }
                for record in matches
            ],
            metadata=dict(metadata or {}),
        )


def create_replay_diagnostics(*, metadata: dict[str, Any] | None = None) -> ReplayDiagnostics:
    """Create a passive replay diagnostics surface."""
    return ReplayDiagnostics(metadata=dict(metadata or {}))


def create_replay_diagnostic_record(
    *,
    kind: ReplayDiagnosticKind = ReplayDiagnosticKind.CUSTOM,
    subject: str = "",
    count: int = 0,
    source_ids: list[str] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ReplayDiagnosticRecord:
    """Create a standalone replay diagnostic record."""
    return ReplayDiagnosticRecord(
        kind=kind,
        subject=subject,
        count=count,
        source_ids=list(source_ids or []),
        evidence=list(evidence or []),
        metadata=dict(metadata or {}),
    )
