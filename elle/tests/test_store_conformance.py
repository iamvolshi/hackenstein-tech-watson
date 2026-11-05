"""Store conformance kit (OCME-006, Shape C first): one contract, every store.

``exercise_store`` proves the behavioral contract against any
``DevelopmentalHistoryStore``. Each implementation gets the same test, so a
future store (any technology) proves itself without new test logic.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elle.domain.ancestry import ProvenanceTrace
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.legislative.bill_outcome import BillOutcome, BillOutcomeStatus
from elle.persistence.boundary import (
    DevelopmentalHistoryStore,
    InMemoryDevelopmentalHistoryStore,
)
from elle.persistence.codec import decode_envelope, encode_envelope
from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore


def exercise_store(store: DevelopmentalHistoryStore) -> None:
    """Run the full boundary contract against a fresh store."""
    scope_a = RuleScope.project("project-gamma")
    scope_b = RuleScope.persona("persona-reviewer")

    ev = Event.create("task_started", payload={"task_id": "T100"}, event_id="ev-1")
    store.append_event(ev)
    assert store.get_events(event_id="ev-1")[0].event_type == "task_started"

    obs = DevelopmentalObservation(
        observation_id="obs-1",
        event_type="metric",
        scope=scope_a,
        payload={"text": "latency 5ms"},
    )
    store.append_observation(obs)
    assert store.get_observations(observation_id="obs-1")[0].payload == {"text": "latency 5ms"}

    ass = Assessment.create(
        concern_id="concern-perf",
        procedure_id="proc-latency",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Low latency",
        assessment_id="ass-1",
    )
    store.append_assessment(ass)
    assert store.get_assessments(concern_id="concern-perf")[0].assessment_id == "ass-1"

    parcel = Parcel.create(event=ev, assessments=[ass], observations=[obs], parcel_id="prc-1")
    store.append_parcel(parcel)
    assert store.get_parcels(parcel_id="prc-1")[0].event.event_id == "ev-1"

    trace = ProvenanceTrace.create_root("milestone", metadata={"s": "1"})
    trace2 = trace.extend("validation", metadata={"verdict": "confirmed"})
    store.append_provenance_trace(trace2)
    assert store.get_provenance_trace(trace2.current_node_id) is not None
    assert len(store.get_ancestry_chain(trace2.current_node_id)) == 2

    gossip = Gossip.create(thesis="checkpoint often", gossip_id="gsp-1")
    store.record_gossip_transition(gossip, note="born gray")
    store.record_gossip_transition(gossip.with_state(GossipState.ACTIVE), note="promoted")
    assert len(store.get_gossip_history("gsp-1")) == 2
    assert store.get_latest_gossip("gsp-1") is not None
    assert store.get_latest_gossip("gsp-1").state == GossipState.ACTIVE  # type: ignore[union-attr]
    with pytest.raises(ValueError, match="terminal Gossip state"):
        terminal = gossip.with_state(GossipState.DISCARDED)
        store.record_gossip_transition(terminal)
        store.record_gossip_transition(terminal.with_state(GossipState.GRAY))

    rule = Rule.create(
        directive="Use strict typing", scope=scope_a, provenance_trace=trace, rule_id="rule-1"
    )
    store.append_rule(rule)
    assert store.get_rules(scope=scope_a)[0].rule_id == "rule-1"
    assert store.get_rules(scope=scope_b) == ()

    bill = Bill.create(
        title="Strict Type Adoption",
        proposition="Adopt strict mode",
        scope=scope_a,
        bill_id="bill-1",
    )
    store.append_bill(bill)
    assert store.get_bills(bill_id="bill-1")[0].title == "Strict Type Adoption"
    assert bill.is_law is False

    # Outcomes are append-only history: recording twice keeps two records.
    outcome = BillOutcome(bill_id="bill-1", status=BillOutcomeStatus.ACCEPTED)
    store.record_bill_outcome(outcome)
    store.record_bill_outcome(outcome)
    outcomes = store.get_bill_outcomes("bill-1")
    assert len(outcomes) == 2
    assert all(o.status == BillOutcomeStatus.ACCEPTED for o in outcomes)
    with pytest.raises(TypeError):
        store.record_bill_outcome(object())  # type: ignore[arg-type]

    # Conflicting identifiers are rejected, never silently merged.
    with pytest.raises(ValueError, match="conflicting entity"):
        store.append_event(Event.create("other", event_id="ev-1"))


def test_in_memory_store_satisfies_contract() -> None:
    exercise_store(InMemoryDevelopmentalHistoryStore())


def test_jsonl_store_satisfies_contract(tmp_path: Path) -> None:
    exercise_store(JsonlDevelopmentalHistoryStore(tmp_path / "history.jsonl"))


def test_jsonl_kill_and_reopen_round_trip(tmp_path: Path) -> None:
    """Everything appended before restart is queryable after, byte-equal."""
    path = tmp_path / "history.jsonl"
    first = JsonlDevelopmentalHistoryStore(path)
    exercise_store(first)
    before = (
        first.get_events(),
        first.get_parcels(),
        first.get_assessments(),
        first.get_observations(),
        first.list_all_gossips(),
        first.get_bills(),
        first.get_rules(),
        first.list_provenance_traces(),
        first.get_bill_outcomes(),
    )

    reopened = JsonlDevelopmentalHistoryStore(path)
    after = (
        reopened.get_events(),
        reopened.get_parcels(),
        reopened.get_assessments(),
        reopened.get_observations(),
        reopened.list_all_gossips(),
        reopened.get_bills(),
        reopened.get_rules(),
        reopened.list_provenance_traces(),
        reopened.get_bill_outcomes(),
    )
    assert after == before


def test_failed_disk_write_resyncs_memory_to_disk(tmp_path: Path) -> None:
    """A failed append must not leave memory ahead of disk."""
    from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore as Jsonl

    path = tmp_path / "flaky.jsonl"
    store = Jsonl(path)
    first = Event.create("boot", event_id="ev-first")
    store.append_event(first)

    calls = {"n": 0}
    original_persist = store._persist  # noqa: SLF001

    def flaky(kind: str, item: object, note: str = "") -> None:
        if calls["n"] == 0:
            calls["n"] += 1
            raise OSError("disk full")
        return original_persist(kind, item, note)

    store._persist = flaky  # type: ignore[method-assign]  # noqa: SLF001
    with pytest.raises(OSError, match="disk full"):
        store.append_event(Event.create("lost", event_id="ev-lost"))
    # Failed item dropped: memory matches disk, store still usable.
    assert store.get_events() == (first,)
    store.append_event(Event.create("kept", event_id="ev-kept"))
    assert [e.event_id for e in store.get_events()] == ["ev-first", "ev-kept"]
    assert [e.event_id for e in Jsonl(path).get_events()] == ["ev-first", "ev-kept"]


def test_torn_write_is_truncated_and_resynced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Partial bytes from a failed write must not persist; memory matches disk."""
    path = tmp_path / "torn.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    first = Event.create("boot", event_id="ev-first")
    store.append_event(first)
    before = path.read_bytes()

    real_open = Path.open

    class _TornHandle:
        """File handle that lands partial bytes on disk, then fails."""

        def __init__(self, raw: object) -> None:
            self._raw = raw

        def write(self, data: bytes) -> int:
            self._raw.write(data[: len(data) // 2])  # type: ignore[union-attr]
            raise OSError("power cut mid-write")

        def flush(self) -> None:
            pass

        def __enter__(self) -> "_TornHandle":
            return self

        def __exit__(self, *exc: object) -> bool:
            self._raw.close()  # type: ignore[union-attr]
            return False

    def sabotaged_open(self: Path, *args: object, **kwargs: object) -> object:
        handle = real_open(self, *args, **kwargs)  # type: ignore[arg-type]
        mode = args[0] if args else kwargs.get("mode", "r")
        if self == path and isinstance(mode, str) and "a" in mode:
            return _TornHandle(handle)
        return handle

    monkeypatch.setattr(Path, "open", sabotaged_open)
    with pytest.raises(OSError, match="power cut mid-write"):
        store.append_event(Event.create("lost", event_id="ev-lost"))
    # No torn bytes on disk; failed item dropped from memory.
    assert path.read_bytes() == before
    assert store.get_events() == (first,)

    monkeypatch.undo()
    store.append_event(Event.create("kept", event_id="ev-kept"))
    assert [e.event_id for e in store.get_events()] == ["ev-first", "ev-kept"]
    assert [e.event_id for e in JsonlDevelopmentalHistoryStore(path).get_events()] == [
        "ev-first",
        "ev-kept",
    ]


def test_replay_failure_preserves_original_oserror(tmp_path: Path) -> None:
    """A failing resync must chain, never substitute, the original OSError."""
    path = tmp_path / "masked.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    store.append_event(Event.create("boot", event_id="ev-first"))

    def failing_persist(kind: str, item: object, note: str = "") -> None:
        raise OSError("disk full")

    def failing_replay() -> None:
        raise ValueError("corrupt history line 1")

    store._persist = failing_persist  # type: ignore[method-assign]  # noqa: SLF001
    store._replay = failing_replay  # type: ignore[method-assign]  # noqa: SLF001
    with pytest.raises(OSError, match="disk full") as excinfo:
        store.append_event(Event.create("lost", event_id="ev-lost"))
    assert isinstance(excinfo.value.__cause__, ValueError)


def test_crash_torn_tail_quarantined_on_open(tmp_path: Path) -> None:
    """A kill -9 between write() and return must not brick the store.

    Torn bytes at the tail are moved to a ``.torn`` sidecar on open;
everything before them loads and the store stays writable.
    """
    path = tmp_path / "crashed.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    first = Event.create("boot", event_id="ev-first")
    store.append_event(first)

    torn = b'{"v":1,"type":"event","data":{"$datacl'
    before = path.read_bytes()
    with path.open("ab") as handle:
        handle.write(torn)

    reopened = JsonlDevelopmentalHistoryStore(path)
    assert reopened.get_events() == (first,)

    sidecar = path.with_name(path.name + ".torn")
    assert sidecar.exists()
    assert torn in sidecar.read_bytes()
    assert path.read_bytes() == before

    reopened.append_event(Event.create("kept", event_id="ev-kept"))
    assert [e.event_id for e in JsonlDevelopmentalHistoryStore(path).get_events()] == [
        "ev-first",
        "ev-kept",
    ]


def test_mid_file_corruption_still_fails_loud(tmp_path: Path) -> None:
    """Only the final line qualifies as a crash tear; the rest is corruption."""
    path = tmp_path / "corrupt.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    store.append_event(Event.create("boot", event_id="ev-first"))
    with path.open("ab") as handle:
        handle.write(b"not json at all\n")
    store.append_event(Event.create("kept", event_id="ev-kept"))

    before = path.read_bytes()
    with pytest.raises(ValueError, match="corrupt history line 2"):
        JsonlDevelopmentalHistoryStore(path)
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".torn").exists()


def test_multiple_torn_tails_heal_one_per_open(tmp_path: Path) -> None:
    """A trailing run of crash tears heals in one open; history stays intact."""
    path = tmp_path / "multi-torn.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    first = Event.create("boot", event_id="ev-first")
    store.append_event(first)
    before = path.read_bytes()

    with path.open("ab") as handle:
        handle.write(b'{"v":1,"torn":one\n')
    with path.open("ab") as handle:
        handle.write(b'{"v":1,"torn":two\n')

    reopened = JsonlDevelopmentalHistoryStore(path)
    assert reopened.get_events() == (first,)
    # The whole trailing run quarantined at once; a second open is a no-op.
    second = JsonlDevelopmentalHistoryStore(path)
    assert second.get_events() == (first,)
    assert path.read_bytes() == before
    sidecar = path.with_name(path.name + ".torn")
    assert len(sidecar.read_bytes().strip().splitlines()) == 2

    second.append_event(Event.create("kept", event_id="ev-kept"))
    assert [e.event_id for e in JsonlDevelopmentalHistoryStore(path).get_events()] == [
        "ev-first",
        "ev-kept",
    ]


def test_decodable_invalid_final_line_fails_loud(tmp_path: Path) -> None:
    """A well-formed but unknown-kind final line is corruption, not a tear."""
    path = tmp_path / "invalid-final.jsonl"
    store = JsonlDevelopmentalHistoryStore(path)
    store.append_event(Event.create("boot", event_id="ev-first"))
    with path.open("ab") as handle:
        handle.write(b'{"v":1,"type":"nope","data":{},"note":""}\n')

    before = path.read_bytes()
    with pytest.raises(ValueError, match="unknown record kind"):
        JsonlDevelopmentalHistoryStore(path)
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".torn").exists()


def test_fsync_opt_in_round_trips(tmp_path: Path) -> None:
    """fsync=True persists identically; acknowledged writes reach the disk."""
    path = tmp_path / "durable.jsonl"
    store = JsonlDevelopmentalHistoryStore(path, fsync=True)
    store.append_event(Event.create("boot", event_id="ev-first"))
    assert [e.event_id for e in JsonlDevelopmentalHistoryStore(path).get_events()] == [
        "ev-first"
    ]


def test_codec_envelope_is_versioned_and_tolerant() -> None:
    event = Event.create("boot", payload={"ok": True}, event_id="ev-x")
    envelope = encode_envelope("event", event, "note")
    assert envelope["v"] == 1
    kind, item, note = decode_envelope(envelope)
    assert (kind, note) == ("event", "note")
    assert item == event

    # Unknown fields do not invalidate stored history.
    tolerant = {"v": 1, "type": "event", "data": dict(envelope["data"])}
    tolerant["data"]["fields"]["future_field"] = "future value"
    _, tolerant_item, _ = decode_envelope(tolerant)
    assert tolerant_item == event

    with pytest.raises(ValueError, match="unsupported storage envelope version"):
        decode_envelope({"v": 999, "type": "event", "data": {}})
