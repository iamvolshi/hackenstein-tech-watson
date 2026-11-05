"""
Numbered Lord runtime boundary.

The machine knows only container numbers. Lord names, functions, prompts,
thresholds, and display labels belong to external container configuration.
This package is inert infrastructure: it defines slots, loaders, packet
contracts, and validation rules without executing model calls or changing
runtime behavior.
"""

from backend.arche.lord_runtime.slot_registry import (
    VALID_CONTAINER_IDS,
    SlotReference,
    build_slot_references,
    container_key,
    normalize_container_id,
    registered_container_ids,
)
from backend.arche.lord_runtime.packet_contract import LordPacket, LordTrainingValue
from backend.arche.lord_runtime.validator import validate_lord_packet
from backend.arche.lord_runtime.investigation import (
    LORD_INVESTIGATION_VERSION,
    InvestigationEvidence,
    InvestigationStore,
    LordFinding,
    LordFindings,
    LordInvestigation,
    LIFECYCLE_STAGES,
    NOT_INVESTIGATED,
    OBSERVING,
    SUSPICIOUS,
    INVESTIGATING,
    CONCLUDING,
    CONVINCED,
    DISMISSED,
    run_lords,
)

__all__ = [
    "VALID_CONTAINER_IDS",
    "SlotReference",
    "build_slot_references",
    "container_key",
    "normalize_container_id",
    "registered_container_ids",
    "LordPacket",
    "LordTrainingValue",
    "validate_lord_packet",
    "LORD_INVESTIGATION_VERSION",
    "InvestigationEvidence",
    "InvestigationStore",
    "LordFinding",
    "LordFindings",
    "LordInvestigation",
    "LIFECYCLE_STAGES",
    "NOT_INVESTIGATED",
    "OBSERVING",
    "SUSPICIOUS",
    "INVESTIGATING",
    "CONCLUDING",
    "CONVINCED",
    "DISMISSED",
    "run_lords",
]
