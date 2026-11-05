"""In-memory reference implementation of the developmental persistence boundary.

Guarantees strict append-only semantics, historical non-destructiveness,
and complete decoupling from concrete storage technologies.
Single-threaded with linear scans; the correctness reference, not the
performance path.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Optional, TypeVar

from elle.domain.ancestry import AncestryNode, ProvenanceTrace
from elle.domain.assessment import Assessment
from elle.domain.bill import Bill
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.legislative.bill_outcome import BillOutcome
from elle.persistence.boundary import DevelopmentalHistoryStore

T = TypeVar("T")


def _select(items: Iterable[T], predicate: Callable[[T], bool]) -> tuple[T, ...]:
    """Filter stored entities. Linear scan: the reference store optimizes for
    auditability, not query volume. Single-threaded; callers needing
    concurrency or indexed queries want a durable store (OCME-006)."""
    return tuple(item for item in items if predicate(item))


class InMemoryDevelopmentalHistoryStore(DevelopmentalHistoryStore):
    """In-memory reference implementation of the developmental persistence boundary."""

    def __init__(self) -> None:
        self._events: list[Event] = []
        self._parcels: list[Parcel] = []
        self._assessments: list[Assessment] = []
        self._observations: list[DevelopmentalObservation] = []
        self._gossip_log: list[tuple[Gossip, str]] = []
        self._bills: list[Bill] = []
        self._rules: list[Rule] = []
        self._provenance_traces: list[ProvenanceTrace] = []
        self._bill_outcomes: list[BillOutcome] = []

    @staticmethod
    def _append_unique(collection: list[Any], item: Any, identifier: str) -> None:
        """Append an immutable entity, rejecting conflicting identifiers."""
        item_id = getattr(item, identifier)
        existing = [entry for entry in collection if getattr(entry, identifier) == item_id]
        if existing and existing[-1] != item:
            raise ValueError(f"conflicting entity for {identifier}={item_id!r}")
        collection.append(item)

    # -------------------------------------------------------------------
    # Event operations
    # -------------------------------------------------------------------
    def append_event(self, event: Event) -> None:
        if not isinstance(event, Event):
            raise TypeError(f"Expected Event instance, got {type(event).__name__}")
        self._append_unique(self._events, event, "event_id")

    def get_events(self, event_id: Optional[str] = None) -> tuple[Event, ...]:
        if event_id is None:
            return tuple(self._events)
        return _select(self._events, lambda e: e.id == event_id)

    # -------------------------------------------------------------------
    # Parcel operations
    # -------------------------------------------------------------------
    def append_parcel(self, parcel: Parcel) -> None:
        if not isinstance(parcel, Parcel):
            raise TypeError(f"Expected Parcel instance, got {type(parcel).__name__}")
        self._append_unique(self._parcels, parcel, "parcel_id")

    def get_parcels(self, parcel_id: Optional[str] = None) -> tuple[Parcel, ...]:
        if parcel_id is None:
            return tuple(self._parcels)
        return _select(self._parcels, lambda p: p.id == parcel_id)

    # -------------------------------------------------------------------
    # Assessment operations
    # -------------------------------------------------------------------
    def append_assessment(self, assessment: Assessment) -> None:
        if not isinstance(assessment, Assessment):
            raise TypeError(f"Expected Assessment instance, got {type(assessment).__name__}")
        self._append_unique(self._assessments, assessment, "assessment_id")

    def get_assessments(
        self,
        assessment_id: Optional[str] = None,
        concern_id: Optional[str] = None,
    ) -> tuple[Assessment, ...]:
        results: Iterable[Assessment] = self._assessments
        if assessment_id is not None:
            results = _select(results, lambda a: a.assessment_id == assessment_id)
        if concern_id is not None:
            results = _select(results, lambda a: a.concern_id == concern_id)
        return tuple(results)

    # -------------------------------------------------------------------
    # Observation operations
    # -------------------------------------------------------------------
    def append_observation(self, observation: DevelopmentalObservation) -> None:
        if not isinstance(observation, DevelopmentalObservation):
            raise TypeError(
                f"Expected DevelopmentalObservation instance, got {type(observation).__name__}"
            )
        self._append_unique(self._observations, observation, "observation_id")

    def get_observations(
        self, observation_id: Optional[str] = None
    ) -> tuple[DevelopmentalObservation, ...]:
        if observation_id is None:
            return tuple(self._observations)
        return _select(self._observations, lambda o: o.observation_id == observation_id)

    # -------------------------------------------------------------------
    # Gossip operations (GossipRepository)
    # -------------------------------------------------------------------
    def record_gossip_transition(self, gossip: Gossip, note: str = "") -> None:
        if not isinstance(gossip, Gossip):
            raise TypeError(f"Expected Gossip instance, got {type(gossip).__name__}")
        history = self.get_gossip_history(gossip.gossip_id)
        if history:
            previous = history[-1]
            if (
                previous.state in (GossipState.RESOLVED, GossipState.DISCARDED)
                and gossip.state != previous.state
            ):
                raise ValueError("terminal Gossip state cannot transition to a different state")
        self._gossip_log.append((gossip, str(note)))

    def get_gossip_history(self, gossip_id: str) -> tuple[Gossip, ...]:
        return _select((g for g, _ in self._gossip_log), lambda g: g.id == gossip_id)

    def get_latest_gossip(self, gossip_id: str) -> Optional[Gossip]:
        matching = _select((g for g, _ in self._gossip_log), lambda g: g.id == gossip_id)
        if not matching:
            return None
        return matching[-1]

    def list_all_gossips(self) -> tuple[Gossip, ...]:
        return tuple(g for g, _ in self._gossip_log)

    # -------------------------------------------------------------------
    # Bill operations
    # -------------------------------------------------------------------
    def append_bill(self, bill: Bill) -> None:
        if not isinstance(bill, Bill):
            raise TypeError(f"Expected Bill instance, got {type(bill).__name__}")
        self._append_unique(self._bills, bill, "bill_id")

    def get_bills(self, bill_id: Optional[str] = None) -> tuple[Bill, ...]:
        if bill_id is None:
            return tuple(self._bills)
        return _select(self._bills, lambda b: b.bill_id == bill_id)

    # -------------------------------------------------------------------
    # Bill outcome operations (OCME-009: append-only, no dedup — recording
    # twice creates two records, never a rewrite)
    # -------------------------------------------------------------------
    def record_bill_outcome(self, outcome: BillOutcome) -> None:
        if not isinstance(outcome, BillOutcome):
            raise TypeError(f"Expected BillOutcome instance, got {type(outcome).__name__}")
        self._bill_outcomes.append(outcome)

    def get_bill_outcomes(self, bill_id: Optional[str] = None) -> tuple[BillOutcome, ...]:
        if bill_id is None:
            return tuple(self._bill_outcomes)
        return _select(self._bill_outcomes, lambda o: o.bill_id == bill_id)

    # -------------------------------------------------------------------
    # Rule operations
    # -------------------------------------------------------------------
    def append_rule(self, rule: Rule) -> None:
        if not isinstance(rule, Rule):
            raise TypeError(f"Expected Rule instance, got {type(rule).__name__}")
        self._append_unique(self._rules, rule, "rule_id")

    def get_rules(
        self,
        rule_id: Optional[str] = None,
        scope: Optional[RuleScope] = None,
    ) -> tuple[Rule, ...]:
        results: Iterable[Rule] = self._rules
        if rule_id is not None:
            results = _select(results, lambda r: r.rule_id == rule_id)
        if scope is not None:
            results = _select(results, lambda r: r.scope == scope)
        return tuple(results)

    # -------------------------------------------------------------------
    # Ancestry operations (AncestryRepository)
    # -------------------------------------------------------------------
    def append_provenance_trace(self, trace: ProvenanceTrace) -> None:
        if not isinstance(trace, ProvenanceTrace):
            raise TypeError(f"Expected ProvenanceTrace instance, got {type(trace).__name__}")
        if not trace.verify_integrity():
            raise ValueError("Cannot append an invalid provenance trace")
        duplicates = [
            entry for entry in self._provenance_traces if entry.trace_id == trace.trace_id
        ]
        if duplicates and duplicates[-1] != trace:
            raise ValueError(f"conflicting provenance trace id: {trace.trace_id!r}")
        self._provenance_traces.append(trace)

    def get_provenance_trace(self, root_id_or_trace_id: str) -> Optional[ProvenanceTrace]:
        for trace in reversed(self._provenance_traces):
            if trace.trace_id == root_id_or_trace_id:
                return trace
            if trace.root_node_id == root_id_or_trace_id:
                return trace
            if trace.current_node_id == root_id_or_trace_id:
                return trace
            if trace.get_node(root_id_or_trace_id) is not None:
                return trace
        return None

    def get_ancestry_chain(self, node_id: str) -> tuple[AncestryNode, ...]:
        """Retrieve the node's complete ancestor set in append order.

        For linearly extended traces this is exactly the root-to-node chain;
        for DAG-shaped traces every ancestor is included, not just the
        first-parent path.
        """
        for trace in reversed(self._provenance_traces):
            target_node = trace.get_node(node_id)
            if target_node is not None:
                ancestors: set[str] = set()
                pending = [target_node]
                while pending:
                    current = pending.pop()
                    if current.node_id in ancestors:
                        continue
                    ancestors.add(current.node_id)
                    pending.extend(
                        parent
                        for parent_id in current.parent_ids
                        if (parent := trace.get_node(parent_id)) is not None
                    )
                return tuple(node for node in trace.nodes if node.node_id in ancestors)
        return ()

    def list_provenance_traces(self) -> tuple[ProvenanceTrace, ...]:
        return tuple(self._provenance_traces)
