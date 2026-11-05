"""Tests for deterministic temporal-event identity.

Identity is a pure function of event_type + source_ref + normalized timestamp_key
— no UUIDs, no creation timestamps, no storage location, no Firestore ids
(OCME-012 §Identity).
"""

from __future__ import annotations

import hashlib

import pytest

from erie.tempus.identity import (
    CANONICAL_EVENT_PREFIX,
    EVENT_PREFIX,
    IDENTITY_HASH_LENGTH,
    SEPARATOR,
    canonical_event_id,
    event_id,
    event_identity,
    is_event_known,
    normalize_source_ref,
    normalize_timestamp_key,
    source_order_weight,
)
from erie.tempus.models import (
    EventTimestamp,
    TemporalEventType,
    TemporalResolution,
)


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _truncate(digest: str) -> str:
    return digest[:IDENTITY_HASH_LENGTH]


def _expected_event_id(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
) -> str:
    payload = f"{event_type.value}{SEPARATOR}{normalize_source_ref(source_ref)}{SEPARATOR}{normalize_timestamp_key(ts)}"
    return f"{EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def _expected_canonical_id(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
) -> str:
    payload = f"{event_type.value}{SEPARATOR}{normalize_source_ref(source_ref)}{SEPARATOR}{normalize_timestamp_key(ts)}"
    return f"{CANONICAL_EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


@pytest.fixture
def exact_ts() -> EventTimestamp:
    return EventTimestamp(
        epoch_millis=1_700_000_000_000,
        resolution=TemporalResolution.EXACT,
    )


@pytest.fixture
def inferred_ts() -> EventTimestamp:
    return EventTimestamp(
        epoch_millis=1_700_000_000_000,
        resolution=TemporalResolution.INFERRED,
    )


@pytest.fixture
def unknown_ts() -> EventTimestamp:
    return EventTimestamp(
        epoch_millis=None,
        resolution=TemporalResolution.UNKNOWN,
    )


class TestNormalizeTimestampKey:
    def test_exact_uses_epoch(self, exact_ts: EventTimestamp) -> None:
        assert normalize_timestamp_key(exact_ts) == "1700000000000"

    def test_inferred_uses_epoch(self, inferred_ts: EventTimestamp) -> None:
        assert normalize_timestamp_key(inferred_ts) == "1700000000000"

    def test_unknown_returns_unknown(self, unknown_ts: EventTimestamp) -> None:
        assert normalize_timestamp_key(unknown_ts) == "unknown"

    def test_partial_date(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.APPROXIMATE,
            partial_date="January 2024",
        )
        assert normalize_timestamp_key(ts) == "partial:january 2024"

    def test_range(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        assert normalize_timestamp_key(ts) == "range:1000|2000"

    def test_range_partial_start(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=None,
            end_epoch_millis=2000,
        )
        assert normalize_timestamp_key(ts) == "range:none|2000"


class TestNormalizeSourceRef:
    def test_lowercase(self) -> None:
        assert normalize_source_ref("Hello World") == "hello world"

    def test_collapses_whitespace(self) -> None:
        assert normalize_source_ref("  source  ref  ") == "source ref"

    def test_empty(self) -> None:
        assert normalize_source_ref("") == ""

    def test_none(self) -> None:
        assert normalize_source_ref(None) == ""  # type: ignore[arg-type]


class TestEventId:
    def test_deterministic_same_inputs(self, exact_ts: EventTimestamp) -> None:
        eid1 = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        eid2 = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        assert eid1 == eid2

    def test_different_inputs_differ(self, exact_ts: EventTimestamp) -> None:
        eid1 = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        eid2 = event_id(TemporalEventType.FINDING, "src_b", exact_ts)
        assert eid1 != eid2

    def test_different_type_differ(self, exact_ts: EventTimestamp) -> None:
        eid1 = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        eid2 = event_id(TemporalEventType.CLAIM, "src_a", exact_ts)
        assert eid1 != eid2

    def test_different_timestamp_differ(self) -> None:
        ts1 = EventTimestamp(epoch_millis=1_000, resolution=TemporalResolution.EXACT)
        ts2 = EventTimestamp(epoch_millis=2_000, resolution=TemporalResolution.EXACT)
        eid1 = event_id(TemporalEventType.FINDING, "src_a", ts1)
        eid2 = event_id(TemporalEventType.FINDING, "src_a", ts2)
        assert eid1 != eid2

    def test_matches_manual_hash(self, exact_ts: EventTimestamp) -> None:
        eid = event_id(TemporalEventType.FINDING, "Src_A", exact_ts)
        assert eid == _expected_event_id(TemporalEventType.FINDING, "Src_A", exact_ts)
        assert eid.startswith(EVENT_PREFIX)
        assert len(eid) == len(EVENT_PREFIX) + IDENTITY_HASH_LENGTH

    def test_source_and_timestamp_separators_do_not_collide(self) -> None:
        exact_ts = EventTimestamp(
            epoch_millis=2,
            resolution=TemporalResolution.EXACT,
        )
        range_ts = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1,
            end_epoch_millis=2,
        )

        source_separator_id = event_id(
            TemporalEventType.FINDING, "a|range:1", exact_ts
        )
        range_separator_id = event_id(
            TemporalEventType.FINDING, "a", range_ts
        )

        assert source_separator_id != range_separator_id

    def test_case_insensitive_source(self, exact_ts: EventTimestamp) -> None:
        eid1 = event_id(TemporalEventType.FINDING, "Src_A", exact_ts)
        eid2 = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        assert eid1 == eid2


class TestCanonicalEventId:
    def test_deterministic(self, exact_ts: EventTimestamp) -> None:
        cid1 = canonical_event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        cid2 = canonical_event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        assert cid1 == cid2

    def test_different_prefix(self, exact_ts: EventTimestamp) -> None:
        eid = event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        cid = canonical_event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        assert eid != cid
        assert cid.startswith(CANONICAL_EVENT_PREFIX)

    def test_matches_manual_hash(self, exact_ts: EventTimestamp) -> None:
        cid = canonical_event_id(TemporalEventType.CLAIM, "Src_B", exact_ts)
        assert cid == _expected_canonical_id(TemporalEventType.CLAIM, "Src_B", exact_ts)


class TestEventIdentity:
    def test_preserves_validated_evidence_count(self, exact_ts: EventTimestamp) -> None:
        identity = event_identity(
            TemporalEventType.FINDING,
            "src_a",
            exact_ts,
            evidence_count=3,
        )
        without_count = event_identity(
            TemporalEventType.FINDING,
            "src_a",
            exact_ts,
        )

        assert identity.evidence_count == 3
        assert identity.event_id == without_count.event_id

    @pytest.mark.parametrize("count", [-1, True, 1.5])
    def test_rejects_invalid_evidence_count(
        self, exact_ts: EventTimestamp, count: object
    ) -> None:
        with pytest.raises(ValueError, match="evidence_count"):
            event_identity(
                TemporalEventType.FINDING,
                "src_a",
                exact_ts,
                evidence_count=count,  # type: ignore[arg-type]
            )

    def test_bundles_ids(self, exact_ts: EventTimestamp) -> None:
        identity = event_identity(TemporalEventType.FINDING, "src_a", exact_ts)
        assert identity.event_id == event_id(TemporalEventType.FINDING, "src_a", exact_ts)
        assert identity.canonical_event_id == canonical_event_id(
            TemporalEventType.FINDING, "src_a", exact_ts
        )
        assert identity.event_type == TemporalEventType.FINDING
        assert identity.resolution == TemporalResolution.EXACT
        assert identity.timestamp_key == "1700000000000"
        assert identity.source_ref == "src_a"


class TestIsEventKnown:
    def test_unknown_not_known(self, unknown_ts: EventTimestamp) -> None:
        assert not is_event_known(unknown_ts)

    def test_exact_known(self, exact_ts: EventTimestamp) -> None:
        assert is_event_known(exact_ts)

    def test_range_known(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        assert is_event_known(ts)

    def test_range_only_none_not_known(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=None,
            end_epoch_millis=None,
        )
        assert not is_event_known(ts)


class TestSourceOrderWeight:
    def test_decision_lowest(self) -> None:
        assert source_order_weight(TemporalEventType.DECISION) == 0

    def test_claim_before_task(self) -> None:
        assert source_order_weight(TemporalEventType.CLAIM) < source_order_weight(TemporalEventType.TASK)

    def test_finding_before_evidence(self) -> None:
        assert source_order_weight(TemporalEventType.FINDING) < source_order_weight(TemporalEventType.EVIDENCE)

    def test_unknown_type_high(self) -> None:
        assert source_order_weight(TemporalEventType.LLM) >= 99
