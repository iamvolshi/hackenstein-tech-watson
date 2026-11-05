"""Append-only JSONL durable store (OCME-006, Shape A).

One JSON object per line; each append writes one line and loads reconstruct
by replay. Human-auditable, trivially versionable, zero-deployment: the most
mechanical mapping to the established append-only semantics.

Assumptions (per the handoff sheet): single writer process, plain writes
(flushed per append; no fsync — the durability bar the approver picks if
stronger is needed), provenance traces serialized fully.

Each append is a single ``write()`` of one line; if the write fails the
file is truncated back to its pre-write size, so a torn line can never
persist from a failed append.

A crash between ``write()`` and return (e.g. ``kill -9``) can still leave
torn bytes at the tail. On open, a trailing run of undecodable record
lines is quarantined to a ``<name>.torn`` sidecar and the file truncated
past it, so a crash can never brick the store. A decodable line anywhere
after the first failure — or a decodable-but-invalid final line — is
genuine corruption and still fails loud.

No technology identifier appears outside this module (and the codec it owns).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable, NoReturn, Optional, Union

from elle.domain.ancestry import AncestryNode, ProvenanceTrace
from elle.domain.assessment import Assessment
from elle.domain.bill import Bill
from elle.domain.event import Event
from elle.domain.gossip import Gossip
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.legislative.bill_outcome import BillOutcome
from elle.persistence.boundary import DevelopmentalHistoryStore
from elle.persistence.codec import decode_envelope, encode_envelope
from elle.persistence.memory import InMemoryDevelopmentalHistoryStore

_KIND_EVENT = "event"
_KIND_PARCEL = "parcel"
_KIND_ASSESSMENT = "assessment"
_KIND_OBSERVATION = "observation"
_KIND_GOSSIP = "gossip"
_KIND_BILL = "bill"
_KIND_RULE = "rule"
_KIND_TRACE = "trace"
_KIND_BILL_OUTCOME = "bill_outcome"


_REPLAY_METHODS = {
    _KIND_EVENT: "append_event",
    _KIND_PARCEL: "append_parcel",
    _KIND_ASSESSMENT: "append_assessment",
    _KIND_OBSERVATION: "append_observation",
    _KIND_BILL: "append_bill",
    _KIND_RULE: "append_rule",
    _KIND_TRACE: "append_provenance_trace",
    _KIND_BILL_OUTCOME: "record_bill_outcome",
}


class JsonlDevelopmentalHistoryStore(DevelopmentalHistoryStore):
    """Single-writer, append-only JSONL implementation of the store boundary.

    ``fsync=True`` opts into crash durability for acknowledged writes
    (fsync per append); the default favors append throughput and relies on
    the OS page cache, with torn-tail quarantine covering process crashes.
    """

    def __init__(self, path: Union[str, Path], fsync: bool = False) -> None:
        self._path = Path(path)
        self._fsync = bool(fsync)
        self._inner: DevelopmentalHistoryStore | None = None
        self._replay()

    @property
    def path(self) -> Path:
        return self._path

    # ------------------------------------------------------------------
    # Replay
    # ------------------------------------------------------------------
    def _replay(self) -> None:
        inner = InMemoryDevelopmentalHistoryStore()
        if self._path.exists():
            content = self._path.read_bytes()
            entries: list[tuple[int, int, bytes]] = []
            offset = 0
            for line_no, raw in enumerate(content.split(b"\n"), start=1):
                if raw.strip():
                    entries.append((line_no, offset, raw))
                offset += len(raw) + 1
            failed_decode_lineno: int | None = None
            try:
                for line_no, _, raw in entries:
                    try:
                        envelope = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        failed_decode_lineno = line_no
                        raise ValueError(
                            f"corrupt history line {line_no} in {self._path}"
                        ) from exc
                    kind, item, note = decode_envelope(envelope)
                    self._replay_one(inner, kind, item, note, line_no)
            except ValueError:
                if failed_decode_lineno is not None and self._is_torn_tail_run(
                    entries, failed_decode_lineno
                ):
                    tail_offset = next(
                        offset for line_no, offset, _ in entries
                        if line_no == failed_decode_lineno
                    )
                    self._quarantine_torn_tail(content, tail_offset)
                    return self._replay()
                raise
        self._inner = inner

    @staticmethod
    def _is_torn_tail_run(
        entries: list[tuple[int, int, bytes]], failed_decode_lineno: int
    ) -> bool:
        """True when every record line from the failure to EOF is undecodable.

        A crash tear is undecodable bytes; a decodable line anywhere after
        the failure means genuine mid-file corruption, which must fail loud.
        """
        tail = [
            raw for line_no, _, raw in entries if line_no >= failed_decode_lineno
        ]
        if not tail:
            return False
        for raw in tail:
            try:
                json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            return False
        return True

    def _quarantine_torn_tail(self, content: bytes, tail_offset: int) -> None:
        """Stash undecodable tail bytes in a sidecar and truncate past them.

        Only ever called for the final record line: everything after
        ``tail_offset`` is the torn tail. The bytes are appended to
        ``<name>.torn`` for human audit before the file is truncated.
        """
        torn = content[tail_offset:]
        sidecar = self._path.with_name(self._path.name + ".torn")
        with sidecar.open("ab") as handle:
            handle.write(torn if torn.endswith(b"\n") else torn + b"\n")
            handle.flush()
        with self._path.open("r+b") as handle:
            handle.truncate(tail_offset)

    @staticmethod
    def _replay_one(
        inner: DevelopmentalHistoryStore, kind: str, item: Any, note: str, line_no: int
    ) -> None:
        try:
            if kind == _KIND_GOSSIP:
                inner.record_gossip_transition(item, note=note)
                return
            method_name = _REPLAY_METHODS.get(kind)
            if method_name is None:
                raise ValueError(f"unknown record kind: {kind!r}")
            getattr(inner, method_name)(item)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"invalid {kind} record on history line {line_no}: {exc}"
            ) from exc

    def _store(self) -> DevelopmentalHistoryStore:
        if self._inner is None:
            raise RuntimeError("history store is not initialized")
        return self._inner

    def _append(self, kind: str, item: Any, store_fn: Callable[[Any], None], note: str = "") -> None:
        """Append via the inner store, then persist; one line per entity type."""
        self._mutate_then_persist(kind, item, note, lambda: store_fn(item))

    def _mutate_then_persist(
        self, kind: str, item: Any, note: str, mutate: Callable[[], None]
    ) -> None:
        """Apply an in-memory mutation, then durably persist it.

        Validation failures from ``mutate`` propagate before anything
        reaches disk. If the disk write fails, the file is first truncated
        back to its pre-write size (no torn line persists) and memory is
        replayed from disk, dropping the failed item. The original error
        always propagates: a failing replay is chained as context, never
        substituted.
        """
        mutate()
        try:
            self._persist(kind, item, note)
        except (OSError, ValueError, TypeError) as exc:
            self._resync_after_failure(exc)

    def _resync_after_failure(self, exc: BaseException) -> NoReturn:
        """Replay memory from disk, preserving the original failure.

        A replay error (possible only if the file was corrupted outside
        this store's own writes) becomes ``__cause__`` context; the
        caller's original exception is what propagates.
        """
        try:
            self._replay()
        except Exception as replay_exc:
            raise exc from replay_exc
        raise exc

    def _truncate_to(self, offset: int) -> None:
        """Trim the file back to ``offset``; errors propagate to the caller."""
        if not self._path.exists():
            return
        with self._path.open("r+b") as handle:
            handle.truncate(offset)

    def _persist(self, kind: str, item: Any, note: str = "") -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(encode_envelope(kind, item, note), separators=(",", ":")) + "\n"
        data = line.encode("utf-8")
        offset = self._path.stat().st_size if self._path.exists() else 0
        try:
            with self._path.open("ab") as handle:
                handle.write(data)
                handle.flush()
                if self._fsync:
                    os.fsync(handle.fileno())
        except OSError as exc:
            try:
                self._truncate_to(offset)
            except OSError as trunc_exc:
                raise exc from trunc_exc
            raise

    # ------------------------------------------------------------------
    # Events / parcels / assessments / observations
    # ------------------------------------------------------------------
    def append_event(self, event: Event) -> None:
        self._append(_KIND_EVENT, event, self._store().append_event)

    def get_events(self, event_id: Optional[str] = None) -> tuple[Event, ...]:
        return self._store().get_events(event_id)

    def append_parcel(self, parcel: Parcel) -> None:
        self._append(_KIND_PARCEL, parcel, self._store().append_parcel)

    def get_parcels(self, parcel_id: Optional[str] = None) -> tuple[Parcel, ...]:
        return self._store().get_parcels(parcel_id)

    def append_assessment(self, assessment: Assessment) -> None:
        self._append(_KIND_ASSESSMENT, assessment, self._store().append_assessment)

    def get_assessments(
        self,
        assessment_id: Optional[str] = None,
        concern_id: Optional[str] = None,
    ) -> tuple[Assessment, ...]:
        return self._store().get_assessments(assessment_id, concern_id)

    def append_observation(self, observation: DevelopmentalObservation) -> None:
        self._append(_KIND_OBSERVATION, observation, self._store().append_observation)

    def get_observations(
        self, observation_id: Optional[str] = None
    ) -> tuple[DevelopmentalObservation, ...]:
        return self._store().get_observations(observation_id)

    # ------------------------------------------------------------------
    # Gossip
    # ------------------------------------------------------------------
    def record_gossip_transition(self, gossip: Gossip, note: str = "") -> None:
        self._append(
            _KIND_GOSSIP,
            gossip,
            lambda item: self._store().record_gossip_transition(item, note=note),
            note,
        )

    def get_gossip_history(self, gossip_id: str) -> tuple[Gossip, ...]:
        return self._store().get_gossip_history(gossip_id)

    def get_latest_gossip(self, gossip_id: str) -> Optional[Gossip]:
        return self._store().get_latest_gossip(gossip_id)

    def list_all_gossips(self) -> tuple[Gossip, ...]:
        return self._store().list_all_gossips()

    # ------------------------------------------------------------------
    # Bills / outcomes / rules
    # ------------------------------------------------------------------
    def append_bill(self, bill: Bill) -> None:
        self._append(_KIND_BILL, bill, self._store().append_bill)

    def get_bills(self, bill_id: Optional[str] = None) -> tuple[Bill, ...]:
        return self._store().get_bills(bill_id)

    def record_bill_outcome(self, outcome: BillOutcome) -> None:
        self._append(_KIND_BILL_OUTCOME, outcome, self._store().record_bill_outcome)

    def get_bill_outcomes(self, bill_id: Optional[str] = None) -> tuple[BillOutcome, ...]:
        return self._store().get_bill_outcomes(bill_id)

    def append_rule(self, rule: Rule) -> None:
        self._append(_KIND_RULE, rule, self._store().append_rule)

    def get_rules(
        self,
        rule_id: Optional[str] = None,
        scope: Optional[RuleScope] = None,
    ) -> tuple[Rule, ...]:
        return self._store().get_rules(rule_id, scope)

    # ------------------------------------------------------------------
    # Ancestry
    # ------------------------------------------------------------------
    def append_provenance_trace(self, trace: ProvenanceTrace) -> None:
        self._append(_KIND_TRACE, trace, self._store().append_provenance_trace)

    def get_provenance_trace(self, root_id_or_trace_id: str) -> Optional[ProvenanceTrace]:
        return self._store().get_provenance_trace(root_id_or_trace_id)

    def get_ancestry_chain(self, node_id: str) -> tuple[AncestryNode, ...]:
        return self._store().get_ancestry_chain(node_id)

    def list_provenance_traces(self) -> tuple[ProvenanceTrace, ...]:
        return self._store().list_provenance_traces()
