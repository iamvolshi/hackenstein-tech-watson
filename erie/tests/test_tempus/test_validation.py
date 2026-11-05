"""Tests for temporal validation.

Covers: interval validation, chronology consistency, timestamp normalization
validation, provenance integrity, confidence bounds, and identity consistency.
(OCME-012 §Validation)
"""

from __future__ import annotations

import pytest

from erie.tempus.identity import (
    canonical_event_id,
    event_id,
)
from erie.tempus.models import (
    CanonicalTimelineEvent,
    EventInterval,
    EventTimestamp,
    TemporalConfidence,
    TemporalEventType,
    TemporalResolution,
    TimelineEvent,
    TimelineProvenance,
)
from erie.tempus.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_timeline_event,
    validate_event_interval,
    validate_event_timestamp,
    validate_temporal_confidence,
    validate_timeline_event,
    validate_timeline_provenance,
)


def _exact_ts(millis: int | None = 1_700_000_000_000) -> EventTimestamp:
    return EventTimestamp(epoch_millis=millis, resolution=TemporalResolution.EXACT)


def _make_event(
    event_type: TemporalEventType = TemporalEventType.FINDING,
    epoch_millis: int | None = 1_700_000_000_000,
    resolution: TemporalResolution = TemporalResolution.EXACT,
    source_ref: str = "src_a",
) -> TimelineEvent:
    ts = EventTimestamp(epoch_millis=epoch_millis, resolution=resolution)
    eid = event_id(event_type, source_ref, ts)
    return TimelineEvent(
        event_id=eid,
        source_ref=source_ref,
        event_type=event_type,
        timestamp=ts,
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)
        assert result.issues == ()

    def test_fail(self) -> None:
        issue = ValidationIssue(code="test", message="test message")
        result = ValidationResult.fail(issue)
        assert not result.valid
        assert not bool(result)
        assert len(result.issues) == 1

    def test_bool(self) -> None:
        assert bool(ValidationResult.ok())
        assert not bool(ValidationResult.fail(ValidationIssue(code="x", message="y")))


class TestValidateEventTimestamp:
    def test_valid_exact(self) -> None:
        result = validate_event_timestamp(_exact_ts())
        assert result.valid

    def test_none_invalid(self) -> None:
        result = validate_event_timestamp(None)
        assert not result.valid

    def test_unknown_with_epoch_invalid(self) -> None:
        ts = EventTimestamp(
            epoch_millis=1000,
            resolution=TemporalResolution.UNKNOWN,
        )
        result = validate_event_timestamp(ts)
        assert not result.valid

    def test_non_finite_timestamp_confidence_invalid(self) -> None:
        timestamp = EventTimestamp(confidence=float("nan"))

        result = validate_event_timestamp(timestamp)

        assert not result.valid
        assert any(
            issue.code == "timestamp_confidence_out_of_range"
            for issue in result.issues
        )

    def test_non_range_timestamp_rejects_range_bounds(self) -> None:
        timestamp = EventTimestamp(
            epoch_millis=1_000,
            resolution=TemporalResolution.EXACT,
            start_epoch_millis=500,
            end_epoch_millis=2_000,
        )

        result = validate_event_timestamp(timestamp)

        assert not result.valid
        assert any(
            issue.code == "range_bounds_on_non_range"
            for issue in result.issues
        )

    def test_range_start_after_end_invalid(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=2000,
            end_epoch_millis=1000,
        )
        result = validate_event_timestamp(ts)
        assert not result.valid

    @pytest.mark.parametrize("value", [True, 1.5, "1000"])
    def test_epoch_millis_must_be_an_integer(
        self, value: object
    ) -> None:
        result = validate_event_timestamp(
            EventTimestamp(epoch_millis=value)  # type: ignore[arg-type]
        )

        assert not result.valid
        assert any(issue.code == "invalid_epoch_millis_type" for issue in result.issues)

    def test_malformed_range_epoch_returns_validation_issue(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis="not-an-epoch",  # type: ignore[arg-type]
            end_epoch_millis=2_000,
        )

        result = validate_event_timestamp(timestamp)

        assert not result.valid
        assert any(
            issue.code == "invalid_start_epoch_millis_type"
            for issue in result.issues
        )

    def test_malformed_interval_endpoint_does_not_raise(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis="bad"),  # type: ignore[arg-type]
            end=_exact_ts(2_000),
        )

        result = validate_event_interval(interval)

        assert not result.valid
        assert any(
            issue.code == "invalid_epoch_millis_type"
            for issue in result.issues
        )

    def test_negative_epoch_invalid(self) -> None:
        ts = EventTimestamp(epoch_millis=-1, resolution=TemporalResolution.EXACT)
        result = validate_event_timestamp(ts)
        assert not result.valid

    def test_range_with_point_epoch_invalid(self) -> None:
        ts = EventTimestamp(
            epoch_millis=1000,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=500,
            end_epoch_millis=2000,
        )
        result = validate_event_timestamp(ts)
        assert not result.valid


class TestValidateEventInterval:
    def test_valid_interval(self) -> None:
        interval = EventInterval(
            start=_exact_ts(1000),
            end=_exact_ts(2000),
        )
        result = validate_event_interval(interval)
        assert result.valid

    def test_exact_interval_duration_must_match_endpoints(self) -> None:
        interval = EventInterval(
            start=_exact_ts(1_000),
            end=_exact_ts(2_000),
            duration_ms=999,
        )

        result = validate_event_interval(interval)

        assert not result.valid
        assert any(issue.code == "duration_mismatch" for issue in result.issues)

    def test_start_after_end_invalid(self) -> None:
        interval = EventInterval(
            start=_exact_ts(2000),
            end=_exact_ts(1000),
        )
        result = validate_event_interval(interval)
        assert not result.valid

    def test_none_interval_ok(self) -> None:
        result = validate_event_interval(None)
        assert result.valid

    @pytest.mark.parametrize("duration", [True, 1.5, "1000"])
    def test_duration_must_be_an_integer(self, duration: object) -> None:
        interval = EventInterval(
            start=_exact_ts(1_000),
            end=_exact_ts(2_000),
            duration_ms=duration,  # type: ignore[arg-type]
        )

        result = validate_event_interval(interval)

        assert not result.valid
        assert any(issue.code == "invalid_duration_type" for issue in result.issues)

    def test_negative_duration_invalid(self) -> None:
        interval = EventInterval(
            start=_exact_ts(1000),
            end=_exact_ts(2000),
            duration_ms=-500,
        )
        result = validate_event_interval(interval)
        assert not result.valid


class TestValidateTemporalConfidence:
    def test_valid(self) -> None:
        result = validate_temporal_confidence(TemporalConfidence(level=0.8))
        assert result.valid

    def test_wrong_type_returns_validation_issue(self) -> None:
        result = validate_temporal_confidence("bad")  # type: ignore[arg-type]

        assert not result.valid
        assert any(
            issue.code == "invalid_temporal_confidence_type"
            for issue in result.issues
        )

    def test_none_ok(self) -> None:
        result = validate_temporal_confidence(None)
        assert result.valid

    def test_level_out_of_range_high(self) -> None:
        with pytest.raises(ValueError):
            TemporalConfidence(level=1.5)

    def test_level_out_of_range_low(self) -> None:
        with pytest.raises(ValueError):
            TemporalConfidence(level=-0.1)


class TestValidateTimelineEvent:
    def test_valid_event(self) -> None:
        event = _make_event()
        result = validate_timeline_event(event)
        assert result.valid

    def test_invalid_phase_enums_are_reported(self) -> None:
        timestamp = _exact_ts()
        event = TimelineEvent(
            event_id=event_id(TemporalEventType.FINDING, "src_a", timestamp),
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=timestamp,
            phase="unrecognized",  # type: ignore[arg-type]
            chronos_phase="unrecognized",  # type: ignore[arg-type]
        )

        result = validate_timeline_event(event)

        assert not result.valid
        assert any(issue.code == "invalid_phase" for issue in result.issues)
        assert any(issue.code == "invalid_chronos_phase" for issue in result.issues)

    def test_invalid_provenance_rejected(self) -> None:
        # An event carrying provenance that violates invariants (empty origin)
        # must be reported invalid, not silently accepted.
        ts = _exact_ts()
        event = TimelineEvent(
            event_id=event_id(TemporalEventType.FINDING, "src_a", ts),
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=ts,
            provenance=TimelineProvenance(origin="", creator=""),
        )
        result = validate_timeline_event(event)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)

    def test_none_invalid(self) -> None:
        result = validate_timeline_event(None)
        assert not result.valid

    def test_invalid_id_prefix(self) -> None:
        ts = _exact_ts()
        event = TimelineEvent(
            event_id="bad_id",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=ts,
        )
        result = validate_timeline_event(event)
        assert not result.valid

    def test_invalid_event_type_is_reported_without_identity_crash(self) -> None:
        timestamp = _exact_ts()
        event = TimelineEvent(
            event_id="event_bad",
            source_ref="src_a",
            event_type="finding",  # type: ignore[arg-type]
            timestamp=timestamp,
        )

        result = validate_timeline_event(event)

        assert not result.valid
        assert any(issue.code == "invalid_event_type" for issue in result.issues)

    def test_id_mismatch(self) -> None:
        ts = _exact_ts()
        event = TimelineEvent(
            event_id="event_wrong",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=ts,
        )
        result = validate_timeline_event(event)
        assert not result.valid
        assert any(i.code == "event_id_mismatch" for i in result.issues)

    def test_empty_source_ref(self) -> None:
        ts = _exact_ts()
        eid = event_id(TemporalEventType.FINDING, "  ", ts)
        event = TimelineEvent(
            event_id=eid,
            source_ref="  ",
            event_type=TemporalEventType.FINDING,
            timestamp=ts,
        )
        result = validate_timeline_event(event)
        assert not result.valid


class TestValidateCanonicalTimelineEvent:
    def test_valid_canonical(self) -> None:
        event = _make_event()
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        canonical = CanonicalTimelineEvent(
            canonical_event_id=cid,
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )
        result = validate_canonical_timeline_event(canonical)
        assert result.valid

    def test_self_duplicate_invalid(self) -> None:
        event = _make_event()
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        canonical = CanonicalTimelineEvent(
            canonical_event_id=cid,
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
            exact_duplicate_of=cid,
        )
        result = validate_canonical_timeline_event(canonical)
        assert not result.valid

    def test_invalid_duplicate_of_format(self) -> None:
        event = _make_event()
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        canonical = CanonicalTimelineEvent(
            canonical_event_id=cid,
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
            exact_duplicate_of="bad_prefix",
        )
        result = validate_canonical_timeline_event(canonical)
        assert not result.valid

    def test_none_invalid(self) -> None:
        result = validate_canonical_timeline_event(None)
        assert not result.valid

    def test_canonical_event_id_mismatch_is_reported(self) -> None:
        event = _make_event()
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        canonical = CanonicalTimelineEvent(
            canonical_event_id=cid,
            event_id="event_wrong",
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )

        result = validate_canonical_timeline_event(canonical)

        assert not result.valid
        assert any(issue.code == "event_id_mismatch" for issue in result.issues)

    def test_canonical_id_mismatch(self) -> None:
        event = _make_event()
        canonical = CanonicalTimelineEvent(
            canonical_event_id="canonical_event_wrong",
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )
        result = validate_canonical_timeline_event(canonical)
        assert not result.valid


class TestValidateTimelineProvenance:
    def test_valid(self) -> None:
        prov = TimelineProvenance(origin="test", creator="analyst", confidence=0.9)
        result = validate_timeline_provenance(prov)
        assert result.valid

    def test_wrong_type_returns_validation_issue(self) -> None:
        result = validate_timeline_provenance("bad")  # type: ignore[arg-type]

        assert not result.valid
        assert any(
            issue.code == "invalid_timeline_provenance_type"
            for issue in result.issues
        )

    def test_none_ok(self) -> None:
        result = validate_timeline_provenance(None)
        assert result.valid

    def test_missing_origin(self) -> None:
        prov = TimelineProvenance(origin="", creator="analyst")
        result = validate_timeline_provenance(prov)
        assert not result.valid

    def test_missing_creator(self) -> None:
        prov = TimelineProvenance(origin="test", creator="")
        result = validate_timeline_provenance(prov)
        assert not result.valid

    def test_confidence_out_of_range(self) -> None:
        prov = TimelineProvenance(origin="test", creator="analyst", confidence=1.5)
        result = validate_timeline_provenance(prov)
        assert not result.valid

    def test_empty_derivation_entry(self) -> None:
        prov = TimelineProvenance(origin="test", creator="analyst", derivation_chain=("valid", "  "))
        result = validate_timeline_provenance(prov)
        assert not result.valid


def test_nan_timeline_provenance_confidence_is_invalid() -> None:
    provenance = TimelineProvenance(
        origin="test",
        creator="analyst",
        confidence=float("nan"),
    )

    result = validate_timeline_provenance(provenance)

    assert not result.valid
    assert any(issue.code == "confidence_out_of_range" for issue in result.issues)


@pytest.mark.parametrize(
    "changes",
    [
        {"derivation_chain": None},
        {"authority": "l1"},
        {"metadata": []},
        {"chain_of_custody": (None,)},
    ],
)
def test_malformed_provenance_fields_return_issues(changes: dict[str, object]) -> None:
    provenance = TimelineProvenance(origin="test", creator="analyst", **changes)  # type: ignore[arg-type]

    result = validate_timeline_provenance(provenance)

    assert not result.valid
    assert result.issues
