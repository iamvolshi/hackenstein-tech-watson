"""ELLE — External Learning Loop Engine.

ERIE externalizes knowing. ELLE externalizes learning.
"""

from __future__ import annotations

from elle.application.rule_application import RuleApplicationService
from elle.domain.ancestry import AncestryNode, ProvenanceTrace
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation, ObservationLog
from elle.domain.parcel import Parcel
from elle.domain.procedure import Procedure, ProcedureDescriptor
from elle.domain.rule import Rule, filter_applicable_rules, is_scope_compatible
from elle.domain.scope import RuleScope, ScopeLevel
from elle.interfaces.cognitive import (
    CognitiveMessage,
    CognitiveProvider,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveRole,
    CognitiveUsage,
)
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingProvider,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.interfaces.sharon import SharonHoldItem, SharonHoldSurface
from elle.learning.epistemic_trigger import EpistemicTriggerPolicy
from elle.learning.fast_path import (
    AuthoritativeInstruction,
    create_authoritative_bill,
    enact_authoritative_bill,
    enact_authoritative_rule,
)
from elle.learning.slow_path import SlowPathCoordinator, SlowPathProgressionResult
from elle.legislative.bill_outcome import BillAcceptancePort, BillOutcome, BillOutcomeStatus
from elle.maturity.signals import (
    ContradictionHistory,
    DevelopmentalSignalProfile,
    RecurrenceFrequency,
    inspect_contradiction_history,
    measure_chronological_separation,
    measure_experiential_separation,
    measure_recurrence_and_frequency,
)
from elle.persistence.boundary import (
    AncestryRepository,
    DevelopmentalHistoryStore,
    GossipRepository,
    InMemoryDevelopmentalHistoryStore,
)
from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore

__version__ = "0.1.0"

__all__ = [
    "AncestryNode",
    "AncestryRepository",
    "Assessment",
    "AssessmentVerdict",
    "AuthoritativeInstruction",
    "Bill",
    "BillAcceptancePort",
    "BillOutcome",
    "BillOutcomeStatus",
    "CognitiveMessage",
    "CognitiveProvider",
    "CognitiveRequest",
    "CognitiveResponse",
    "CognitiveRole",
    "CognitiveUsage",
    "Concern",
    "ContradictionHistory",
    "DevelopmentalHistoryStore",
    "DevelopmentalObservation",
    "DevelopmentalSignalProfile",
    "EpistemicEvidence",
    "EpistemicTriggerPolicy",
    "EpistemicGroundingProvider",
    "EpistemicGroundingStatus",
    "EpistemicInquiry",
    "Event",
    "Gossip",
    "GossipRepository",
    "GossipState",
    "InMemoryDevelopmentalHistoryStore",
    "JsonlDevelopmentalHistoryStore",
    "ObservationLog",
    "Parcel",
    "Procedure",
    "ProcedureDescriptor",
    "ProvenanceTrace",
    "RecurrenceFrequency",
    "Rule",
    "RuleApplicationService",
    "RuleScope",
    "ScopeLevel",
    "SharonHoldItem",
    "SharonHoldSurface",
    "SlowPathCoordinator",
    "SlowPathProgressionResult",
    "create_authoritative_bill",
    "enact_authoritative_bill",
    "enact_authoritative_rule",
    "filter_applicable_rules",
    "inspect_contradiction_history",
    "is_scope_compatible",
    "measure_chronological_separation",
    "measure_experiential_separation",
    "measure_recurrence_and_frequency",
]
