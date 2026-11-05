"""Packet family registry and specs for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


PACKET_FAMILY_VERSION = "0.1.0"

PACKET_FAMILIES = {
    "OBSERVABLE": "variable normalized telemetry from Packet Broker",
    "SYS64": "fast behavioral control signal",
    "CIS64": "compact continuity / identity / state signal",
    "MOMENT64": "compact timestamp + moment identity marker",
    "OUT128": "outcome and consequence packet",
    "CONF256": "confidence and belief packet",
    "TRUST128": "trust-state packet",
    "PRESSURE128": "behavioral pressure packet",
    "STATE128": "state/mode compressor packet",
    "LESSON256": "distilled lesson candidate packet",
    "ARCHIVE": "full transcript, evidence, sidecars, and long-term memory",
}


@dataclass(slots=True)
class PacketFamilySpec:
    """Human-readable packet-family specification.

    This is documentation in code. It does not enforce binary layout yet.
    """

    family: str
    byte_budget: int | None
    purpose: str
    owns: tuple[str, ...] = ()
    offloads_to: tuple[str, ...] = ()
    notes: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable packet-family spec."""
        return asdict(self)


PACKET_FAMILY_SPECS: tuple[PacketFamilySpec, ...] = (
    PacketFamilySpec(
        family="SYS64",
        byte_budget=64,
        purpose="fast behavioral control signal: what is happening right now?",
        owns=(
            "packet identity",
            "state/mode hint",
            "attention priority",
            "risk/trust/confidence shadows",
            "novelty/contradiction/memory-hit shadows",
            "tribunal vote bits",
            "routing hint",
            "outcome pointer",
        ),
        offloads_to=("OUT128", "CONF256", "TRUST128", "PRESSURE128", "ARCHIVE"),
    ),
    PacketFamilySpec(
        family="OUT128",
        byte_budget=128,
        purpose="outcome and consequence packet: what happened because of what we did?",
        owns=(
            "outcome identity",
            "linked SYS64 id",
            "outcome class",
            "success/fail/partial result",
            "user reaction shadow",
            "risk/trust/confidence deltas",
            "state/mode deltas",
            "lesson candidate flag",
            "archive pointer",
        ),
        offloads_to=("ARCHIVE", "LESSON256"),
    ),
    PacketFamilySpec(
        family="CONF256",
        byte_budget=256,
        purpose="confidence and belief packet: why did we believe that?",
        owns=(
            "confidence score",
            "certainty score",
            "evidence strength",
            "counterevidence strength",
            "source engines",
            "disagreement map",
            "freshness/staleness",
            "review needs",
            "sidecar pointer",
        ),
        offloads_to=("ARCHIVE",),
    ),
    PacketFamilySpec(
        family="TRUST128",
        byte_budget=128,
        purpose="trust-state packet: how much faith do we have?",
        owns=(
            "trust score",
            "trust direction",
            "relationship reliability",
            "source reliability",
            "route permission shadow",
            "decay/freshness shadow",
        ),
        offloads_to=("CONF256", "ARCHIVE"),
    ),
    PacketFamilySpec(
        family="PRESSURE128",
        byte_budget=128,
        purpose="behavioral pressure packet: how urgently should we care?",
        owns=(
            "pressure level",
            "novelty pressure",
            "threat pressure",
            "social pressure",
            "reward pressure",
            "drift pressure",
            "release recommendation",
        ),
        offloads_to=("SYS64", "STATE128", "ARCHIVE"),
    ),
    PacketFamilySpec(
        family="STATE128",
        byte_budget=128,
        purpose="state/mode compressor packet: where is the engine behaviorally?",
        owns=(
            "state id",
            "mode id",
            "authority level",
            "compressor settings",
            "transition reason shadow",
            "stability/hysteresis shadow",
        ),
        offloads_to=("ARCHIVE",),
    ),
)
