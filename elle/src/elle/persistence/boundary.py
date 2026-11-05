"""Persistence contracts for auditable emergence, developmental history, and ancestry.

ELLE externalizes learning. All persistence contracts in this module adhere to
strict append-only semantics to guarantee non-destructive historical traceability,
preserving contradictions, discarded hypotheses, and complete provenance traces.

The in-memory reference implementation lives in
:mod:`elle.persistence.memory`; it is re-exported here so existing
``elle.persistence.boundary`` imports keep working.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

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


class AncestryRepository(ABC):
    """Abstract boundary for persisting and querying provenance and ancestry trees."""

    @abstractmethod
    def append_provenance_trace(self, trace: ProvenanceTrace) -> None:
        """Append a provenance trace to immutable storage."""
        raise NotImplementedError

    @abstractmethod
    def get_provenance_trace(self, root_id_or_trace_id: str) -> Optional[ProvenanceTrace]:
        """Retrieve a provenance trace by root node ID or trace identity."""
        raise NotImplementedError

    @abstractmethod
    def get_ancestry_chain(self, node_id: str) -> tuple[AncestryNode, ...]:
        """Retrieve the node's complete ancestor set in append order."""
        raise NotImplementedError

    @abstractmethod
    def list_provenance_traces(self) -> tuple[ProvenanceTrace, ...]:
        """List all stored provenance traces in chronological append order."""
        raise NotImplementedError


class GossipRepository(ABC):
    """Abstract boundary for recording gossip state transitions and hypotheses."""

    @abstractmethod
    def record_gossip_transition(self, gossip: Gossip, note: str = "") -> None:
        """Record an append-only snapshot of a gossip revision or state transition."""
        raise NotImplementedError

    @abstractmethod
    def get_gossip_history(self, gossip_id: str) -> tuple[Gossip, ...]:
        """Retrieve the entire developmental lifecycle history of a gossip item by ID."""
        raise NotImplementedError

    @abstractmethod
    def get_latest_gossip(self, gossip_id: str) -> Optional[Gossip]:
        """Retrieve the most recent revision of a gossip item by ID."""
        raise NotImplementedError

    @abstractmethod
    def list_all_gossips(self) -> tuple[Gossip, ...]:
        """List all recorded gossip revisions across all items in append order."""
        raise NotImplementedError


class DevelopmentalHistoryStore(AncestryRepository, GossipRepository, ABC):
    """Unified abstract persistence contract for the ELLE developmental timeline.

    Enforces append-only storage across events, parcels, assessments, observations,
    gossip revisions, legislative bills, enacted rules, and provenance traces.
    """

    @abstractmethod
    def append_event(self, event: Event) -> None:
        """Append an immutable raw event to the timeline."""
        raise NotImplementedError

    @abstractmethod
    def get_events(self, event_id: Optional[str] = None) -> tuple[Event, ...]:
        """Retrieve stored events, optionally filtered by specific event ID."""
        raise NotImplementedError

    @abstractmethod
    def append_parcel(self, parcel: Parcel) -> None:
        """Append an immutable parcel to the developmental store."""
        raise NotImplementedError

    @abstractmethod
    def get_parcels(self, parcel_id: Optional[str] = None) -> tuple[Parcel, ...]:
        """Retrieve stored parcels, optionally filtered by parcel ID."""
        raise NotImplementedError

    @abstractmethod
    def append_assessment(self, assessment: Assessment) -> None:
        """Append a procedure assessment evaluation to the store."""
        raise NotImplementedError

    @abstractmethod
    def get_assessments(
        self,
        assessment_id: Optional[str] = None,
        concern_id: Optional[str] = None,
    ) -> tuple[Assessment, ...]:
        """Retrieve assessments, optionally filtered by ID or concern ID."""
        raise NotImplementedError

    @abstractmethod
    def append_observation(self, observation: DevelopmentalObservation) -> None:
        """Append a developmental observation to the store."""
        raise NotImplementedError

    @abstractmethod
    def get_observations(
        self, observation_id: Optional[str] = None
    ) -> tuple[DevelopmentalObservation, ...]:
        """Retrieve developmental observations, optionally filtered by ID."""
        raise NotImplementedError

    @abstractmethod
    def append_rule(self, rule: Rule) -> None:
        """Append an enacted developmental rule."""
        raise NotImplementedError

    @abstractmethod
    def get_rules(
        self,
        rule_id: Optional[str] = None,
        scope: Optional[RuleScope] = None,
    ) -> tuple[Rule, ...]:
        """Retrieve rules, optionally filtered by rule ID or scope compatibility."""
        raise NotImplementedError

    @abstractmethod
    def append_bill(self, bill: Bill) -> None:
        """Append a legislative bill proposition."""
        raise NotImplementedError

    @abstractmethod
    def get_bills(self, bill_id: Optional[str] = None) -> tuple[Bill, ...]:
        """Retrieve bills, optionally filtered by bill ID."""
        raise NotImplementedError

    @abstractmethod
    def record_bill_outcome(self, outcome: BillOutcome) -> None:
        """Append an externally-decided Bill outcome to immutable history.

        Outcomes arrive via the BillAcceptancePort; no engine path produces
        them. Recording twice creates two records, never a rewrite.
        """
        raise NotImplementedError

    @abstractmethod
    def get_bill_outcomes(self, bill_id: Optional[str] = None) -> tuple[BillOutcome, ...]:
        """Retrieve outcome records, optionally filtered by bill ID."""
        raise NotImplementedError


__all__ = [
    "AncestryRepository",
    "GossipRepository",
    "DevelopmentalHistoryStore",
    "InMemoryDevelopmentalHistoryStore",  # noqa: F822 (lazy __getattr__ re-export)
]


def __getattr__(name: str) -> object:
    # Backwards compatibility: the reference implementation moved to
    # elle.persistence.memory. Lazily re-exported so existing
    # ``elle.persistence.boundary`` imports keep working in either import
    # order; new code should import from elle.persistence.memory.
    if name == "InMemoryDevelopmentalHistoryStore":
        from elle.persistence.memory import InMemoryDevelopmentalHistoryStore

        return InMemoryDevelopmentalHistoryStore
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
