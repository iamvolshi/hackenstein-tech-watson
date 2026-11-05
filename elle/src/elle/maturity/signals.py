"""Deterministic developmental maturity signal measurement.

This module implements deterministic accounting and descriptive signal measurements
over developmental sequences, parcels, and assessments. Crucially, it does not invent
or embed unresolved maturity scoring weights, heuristic pressure formulas, or
scheduling thresholds, maintaining strict alignment with the Intelligence Boundary.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, NamedTuple, Optional, Sequence, Union

from elle._internal import (
    _freeze,
    _require_finite_number,
    _require_mapping,
    _require_non_negative_int,
    _require_unit_interval,
)
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.event import Event
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel


def _extract_timestamp(item: Any) -> Optional[datetime]:
    """Extract UTC datetime from an object or timestamp value."""
    if isinstance(item, datetime):
        if item.tzinfo is None:
            return item.replace(tzinfo=timezone.utc)
        return item.astimezone(timezone.utc)
    for attribute in ("timestamp", "created_at", "recorded_at"):
        ts = getattr(item, attribute, None)
        if isinstance(ts, datetime):
            if ts.tzinfo is None:
                return ts.replace(tzinfo=timezone.utc)
            return ts.astimezone(timezone.utc)
    return None


class RecurrenceFrequency(NamedTuple):
    """Descriptive recurrence count and frequency rate over a baseline span."""

    recurrence_count: int
    frequency: float


@dataclass(frozen=True)
class ContradictionHistory:
    """Descriptive summary of supporting versus contradicting assessments."""

    supporting_count: int
    contradicting_count: int
    neutral_count: int
    total_count: int
    contradiction_ratio: float
    has_contradictions: bool

    def __post_init__(self) -> None:
        for count in (
            self.supporting_count,
            self.contradicting_count,
            self.neutral_count,
            self.total_count,
        ):
            _require_non_negative_int(count, "assessment counts must be non-negative integers")
        if self.total_count != self.supporting_count + self.contradicting_count + self.neutral_count:
            raise ValueError("total_count must equal the sum of verdict counts")
        _require_unit_interval(
            self.contradiction_ratio, "contradiction_ratio must be between 0.0 and 1.0"
        )
        if self.has_contradictions != (self.contradicting_count > 0):
            raise ValueError("has_contradictions does not match contradicting_count")
        expected_ratio = self.contradicting_count / self.total_count if self.total_count else 0.0
        if not math.isclose(self.contradiction_ratio, expected_ratio, rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError("contradiction_ratio does not match the contradiction counts")


@dataclass(frozen=True)
class DevelopmentalSignalProfile:
    """Immutable developmental signal profile capturing descriptive progression metrics.

    This profile strictly records observed metrics without applying normative
    thresholds, scoring policies, or promotion weights.
    """

    chronological_separation_seconds: float
    experiential_separation_turns: int
    recurrence_count: int
    frequency_rate: float
    supporting_assessments: int
    contradicting_assessments: int
    neutral_assessments: int
    contradiction_ratio: float
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_finite_number(
            self.chronological_separation_seconds,
            "chronological_separation_seconds must be a finite number",
        )
        if self.chronological_separation_seconds < 0:
            raise ValueError("chronological separation cannot be negative")
        _require_unit_interval(self.frequency_rate, "frequency_rate must be between 0.0 and 1.0")
        _require_unit_interval(
            self.contradiction_ratio, "contradiction_ratio must be between 0.0 and 1.0"
        )
        assessment_total = (
            self.supporting_assessments + self.contradicting_assessments + self.neutral_assessments
        )
        if assessment_total == 0 and self.contradiction_ratio != 0:
            raise ValueError("contradiction_ratio must be zero without assessments")
        if assessment_total > 0 and not math.isclose(
            self.contradiction_ratio,
            self.contradicting_assessments / assessment_total,
            rel_tol=1e-9,
            abs_tol=1e-12,
        ):
            raise ValueError("contradiction_ratio does not match assessment counts")
        for name in (
            "experiential_separation_turns",
            "recurrence_count",
            "supporting_assessments",
            "contradicting_assessments",
            "neutral_assessments",
        ):
            _require_non_negative_int(getattr(self, name), f"{name} must be a non-negative integer")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @classmethod
    def compute(
        cls,
        *,
        events_or_parcels: Optional[Sequence[Union[Event, Parcel, Any]]] = None,
        observations: Optional[Sequence[Union[DevelopmentalObservation, Any]]] = None,
        assessments: Optional[Sequence[Union[Assessment, Any]]] = None,
        start_timestamp: Optional[datetime] = None,
        end_timestamp: Optional[datetime] = None,
        turn_span: Optional[int] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> DevelopmentalSignalProfile:
        """Compute a deterministic developmental signal profile from input sequences."""
        if assessments is None:
            assessment_items: Sequence[Any] = ()
        else:
            assessment_items = assessments
        if (start_timestamp is None) != (end_timestamp is None):
            raise ValueError("start_timestamp and end_timestamp must be supplied together")
        if start_timestamp is not None and end_timestamp is not None:
            chrono_sep = measure_chronological_separation(start_timestamp, end_timestamp)
        elif events_or_parcels is not None and len(events_or_parcels) > 0:
            chrono_sep = measure_chronological_separation(events_or_parcels)
        elif observations is not None and len(observations) > 0:
            chrono_sep = measure_chronological_separation(observations)
        else:
            chrono_sep = 0.0

        if turn_span is not None:
            if isinstance(turn_span, bool) or not isinstance(turn_span, int) or turn_span < 0:
                raise ValueError("turn_span must be a non-negative integer")
            exp_sep = int(turn_span)
        elif events_or_parcels is not None:
            exp_sep = measure_experiential_separation(events_or_parcels)
        elif observations is not None:
            exp_sep = measure_experiential_separation(observations)
        else:
            exp_sep = 0

        recur_seq = (
            observations
            if observations is not None
            else (events_or_parcels if events_or_parcels is not None else ())
        )
        recur_res = measure_recurrence_and_frequency(
            recur_seq,
            total_span_events=exp_sep if exp_sep > 0 else len(recur_seq),
            total_span_seconds=chrono_sep,
        )

        contradiction_summary = inspect_contradiction_history(assessment_items)

        return cls(
            chronological_separation_seconds=chrono_sep,
            experiential_separation_turns=exp_sep,
            recurrence_count=recur_res.recurrence_count,
            frequency_rate=recur_res.frequency,
            supporting_assessments=contradiction_summary.supporting_count,
            contradicting_assessments=contradiction_summary.contradicting_count,
            neutral_assessments=contradiction_summary.neutral_count,
            contradiction_ratio=contradiction_summary.contradiction_ratio,
            metadata=dict(metadata or {}),
        )


def measure_chronological_separation(
    items_or_start: Union[datetime, Sequence[Any], Any],
    end: Optional[Union[datetime, Any]] = None,
) -> float:
    """Deterministically measure chronological separation in seconds between timestamps or sequence items.

    Args:
        items_or_start: Either a start datetime/entity or a sequence of timestamped items.
        end: Optional end datetime/entity if two endpoints are provided.

    Returns:
        Non-negative float representing the duration in seconds between earliest and latest points.
    """
    if end is not None:
        t1 = _extract_timestamp(items_or_start)
        t2 = _extract_timestamp(end)
        if t1 is None or t2 is None:
            raise ValueError("both endpoints must contain valid timestamps")
        return abs((t2 - t1).total_seconds())

    if isinstance(items_or_start, Sequence) and not isinstance(
        items_or_start, (str, bytes, bytearray)
    ):
        timestamps: list[datetime] = []
        for item in items_or_start:
            ts = _extract_timestamp(item)
            if ts is not None:
                timestamps.append(ts)
        if len(timestamps) < 2:
            return 0.0
        earliest = min(timestamps)
        latest = max(timestamps)
        return max(0.0, (latest - earliest).total_seconds())

    t_single = _extract_timestamp(items_or_start)
    if t_single is None:
        raise ValueError("value must be a datetime, timestamped object, or sequence")
    return 0.0


def measure_experiential_separation(
    start_turn_or_sequence: Union[int, Sequence[Any]],
    end_turn: Optional[int] = None,
) -> int:
    """Deterministically measure experiential separation (sequence turns or event interval distance).

    Args:
        start_turn_or_sequence: Either an integer turn start or a sequence of experiential items.
        end_turn: Optional integer turn end.

    Returns:
        Non-negative integer measuring turn or sequence distance.
    """
    if end_turn is not None:
        if (
            isinstance(start_turn_or_sequence, bool)
            or not isinstance(start_turn_or_sequence, int)
            or isinstance(end_turn, bool)
            or not isinstance(end_turn, int)
        ):
            raise TypeError("turn endpoints must be integers")
        return abs(end_turn - start_turn_or_sequence)

    if isinstance(start_turn_or_sequence, Sequence) and not isinstance(
        start_turn_or_sequence, (str, bytes, bytearray)
    ):
        length = len(start_turn_or_sequence)
        return max(0, length - 1) if length > 0 else 0

    if isinstance(start_turn_or_sequence, int) and not isinstance(start_turn_or_sequence, bool):
        if start_turn_or_sequence < 0:
            raise ValueError("turn must be non-negative")
        return start_turn_or_sequence

    raise TypeError("expected a non-negative turn integer or a sequence")


def measure_recurrence_and_frequency(
    observations_or_events: Sequence[Any],
    total_span_events: Optional[int] = None,
    total_span_seconds: Optional[float] = None,
) -> RecurrenceFrequency:
    """Deterministically calculate count of occurrences and frequency rate.

    Args:
        observations_or_events: Sequence of observed items or occurrences.
        total_span_events: Optional total baseline count of events/turns in the span.
        total_span_seconds: Optional total chronological span in seconds.

    Returns:
        RecurrenceFrequency namedtuple containing (recurrence_count, frequency).
    """
    count = len(observations_or_events)
    if count == 0:
        return RecurrenceFrequency(recurrence_count=0, frequency=0.0)

    if total_span_events is not None:
        _require_non_negative_int(
            total_span_events, "total_span_events must be a non-negative integer"
        )
    if total_span_seconds is not None:
        _require_finite_number(
            total_span_seconds, "total_span_seconds must be a finite non-negative number"
        )
        if total_span_seconds < 0:
            raise ValueError("total_span_seconds must be a finite non-negative number")
    if total_span_events is not None and total_span_events > 0:
        freq = float(count) / float(total_span_events)
    elif total_span_seconds is not None and total_span_seconds > 0:
        freq = float(count) / float(total_span_seconds)
    else:
        freq = 1.0

    freq = min(1.0, max(0.0, freq))

    return RecurrenceFrequency(recurrence_count=count, frequency=freq)


def inspect_contradiction_history(
    assessments: Sequence[Union[Assessment, Mapping[str, Any], Any]],
) -> ContradictionHistory:
    """Deterministically inspect and summarize supporting versus contradicting assessments.

    Verdicts are categorized by meaning without altering policy:
    - ``AssessmentVerdict`` members are classified by semantic role:
      SATISFIED supports, ATTENTION_REQUIRED contradicts, INCONCLUSIVE /
      NOT_APPLICABLE / NEUTRAL stay neutral.
    - Raw or domain-specific string verdicts are classified by keyword sets
      (supporting: PASS, CONFIRMED, VALID, ...; contradicting: FAIL,
      CONTRADICTED, INVALID, ...).

    Args:
        assessments: Sequence of Assessment objects or assessment records.

    Returns:
        ContradictionHistory summary.
    """
    supporting = 0
    contradicting = 0
    neutral = 0

    for item in assessments:
        raw_verdict: Any = None
        if isinstance(item, Assessment):
            raw_verdict = item.verdict
        elif isinstance(item, Mapping):
            # Any Mapping qualifies, not just dict: frozen records
            # (MappingProxyType) must classify identically to plain dicts.
            raw_verdict = item.get("verdict")
        elif hasattr(item, "verdict"):
            raw_verdict = item.verdict

        if isinstance(raw_verdict, AssessmentVerdict):
            if raw_verdict is AssessmentVerdict.SATISFIED:
                supporting += 1
            elif raw_verdict is AssessmentVerdict.ATTENTION_REQUIRED:
                contradicting += 1
            else:
                neutral += 1
            continue

        if isinstance(raw_verdict, str):
            verdict_str = raw_verdict.strip().upper()
        else:
            verdict_str = str(raw_verdict).upper() if raw_verdict is not None else ""

        if verdict_str in {"PASS", "CONFIRMED", "SUPPORTING", "VALID", "ALLOW", "TRUE"}:
            supporting += 1
        elif verdict_str in {
            "FAIL",
            "CONTRADICTED",
            "INVALID",
            "REJECTED",
            "BLOCK",
            "DENY",
            "FALSE",
        }:
            contradicting += 1
        else:
            neutral += 1

    total = supporting + contradicting + neutral
    contradiction_ratio = (float(contradicting) / float(total)) if total > 0 else 0.0
    has_contradictions = contradicting > 0

    return ContradictionHistory(
        supporting_count=supporting,
        contradicting_count=contradicting,
        neutral_count=neutral,
        total_count=total,
        contradiction_ratio=contradiction_ratio,
        has_contradictions=has_contradictions,
    )


def stability_ratio(signal_profile: DevelopmentalSignalProfile) -> float:
    """Deterministic stability ratio in [0.0, 1.0] derived from contradiction signals.

    One minus the contradiction ratio, clamped to the unit interval: 1.0 means
    no contradicting evidence, 0.0 means every assessment contradicts.
    Purely descriptive.
    """
    return min(1.0, max(0.0, 1.0 - signal_profile.contradiction_ratio))
