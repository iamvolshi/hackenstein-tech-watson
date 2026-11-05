"""
ARCHE architecture manifest.

This module is the canonical structural map for the current ARCHEngine scaffold.
It records subsystem order, module ownership, and non-behavior boundaries without
running the engine.

The manifest is for orientation, diagnostics, docs, future boot validation, and
operator-facing guts views.

It does not import subsystem classes, execute pipeline stages, calculate state,
enforce authority, call models, or change behavior.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


MANIFEST_VERSION = "0.2.0"
ARCHITECTURE_REVISION = "ARCHE-V13"
ARCHITECTURE_MODEL = "ATTENTION_PRESSURE_AUTHORITY_ROUTING_DELIVERY"


@dataclass(slots=True)
class ArchitectureLayer:
    """One ARCHE subsystem boundary in the architecture manifest."""

    layer_id: str
    name: str
    module: str
    purpose: str
    owns: tuple[str, ...] = ()
    does_not_own: tuple[str, ...] = ()
    stage_order: int = 0
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable architecture layer."""
        return asdict(self)


@dataclass(slots=True)
class ArchitectureManifest:
    """Canonical structural manifest for ARCHEngine."""

    version: str = MANIFEST_VERSION
    revision: str = ARCHITECTURE_REVISION
    model: str = ARCHITECTURE_MODEL
    layers: list[ArchitectureLayer] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable architecture manifest."""
        return asdict(self)


def default_architecture_manifest() -> ArchitectureManifest:
    """Create the current ARCHE-V13 structural manifest."""
    return ArchitectureManifest(
        layers=[
            ArchitectureLayer(
                "constitution",
                "Constitution",
                "backend.arche.constitution",
                "Defines the engine floor: fundamental ARCHE law cartridges cannot modify.",
                owns=("fundamental engine law",),
                does_not_own=("cartridge identity", "municipal operating rules", "voice"),
                stage_order=0,
            ),
            ArchitectureLayer(
                "governance",
                "Municipal Code + Tribunal Authority",
                "backend.arche.governance",
                "Defines base Municipal Code, cartridge code chapters, code stack, and Tribunal authority objects.",
                owns=("runtime governance law", "admissibility containers", "authority posture"),
                does_not_own=("persona identity", "model generation", "delivery"),
                stage_order=1,
            ),
            ArchitectureLayer(
                "packet",
                "Packet Broker",
                "backend.arche.packet",
                "Creates stable packet identity without deciding meaning.",
                owns=("raw input container", "engine packet identity", "packet trace"),
                does_not_own=("interpretation", "routing", "domain opinion"),
                stage_order=10,
            ),
            ArchitectureLayer(
                "language",
                "Language Layer",
                "backend.arche.language",
                "Carries language, translation, modality, and normalization metadata before detection.",
                owns=("language metadata", "modality metadata", "translation containers"),
                does_not_own=("meaning", "intent", "domain opinion"),
                stage_order=20,
            ),
            ArchitectureLayer(
                "attention",
                "Sniffers + Triage",
                "backend.arche.attention",
                "Detects events and records whether cognition should be spent.",
                owns=("detected events", "attention disposition", "triage trace"),
                does_not_own=("interpretation", "authority", "response"),
                stage_order=30,
            ),
            ArchitectureLayer(
                "chamber",
                "The Chamber + The Lords",
                "backend.arche.chamber",
                "Carries weighted positions from Lord Perception, Lord Recall, Lord Social, Lord Threat, Lord Reward, and Lord Reason.",
                owns=("domain opinions", "Lord profiles", "Chamber frame"),
                does_not_own=("final response", "state/mode authority", "Municipal Code enforcement"),
                stage_order=40,
            ),
            ArchitectureLayer(
                "pressure",
                "Pressure",
                "backend.arche.pressure",
                "Carries pressure packets, pressure stacks, and pressure pot structure.",
                owns=("pressure containers", "pressure pot", "pressure trace"),
                does_not_own=("calculation", "authority", "execution"),
                stage_order=50,
            ),
            ArchitectureLayer(
                "whisperers",
                "Whisperers",
                "backend.arche.whisperers",
                "Carries Ego, Novelty, and Drift long-horizon pressure influences.",
                owns=("stability pressure", "novelty pressure", "drift pressure"),
                does_not_own=("primary evidence", "final authority", "response"),
                stage_order=60,
            ),
            ArchitectureLayer(
                "myth",
                "Myth Interface",
                "backend.arche.myth",
                "Turns residue, archive snapshots, seed evidence, and repeated patterns into governed meaning pressure.",
                owns=("myth residue", "myth patterns", "meaning pressure"),
                does_not_own=("raw memory retrieval", "certainty", "behavior"),
                stage_order=65,
            ),
            ArchitectureLayer(
                "state_mode",
                "State / Mode Authority",
                "backend.arche.state_mode",
                "Defines state as posture and mode as authority.",
                owns=("state definitions", "mode definitions", "state/mode authority containers"),
                does_not_own=("persona", "selection logic", "execution"),
                stage_order=70,
            ),
            ArchitectureLayer(
                "core",
                "COREdination",
                "backend.arche.core",
                "Receives admissible context and assembles response seed inside authority container.",
                owns=("core context", "response seed", "async seed candidates"),
                does_not_own=("governance", "model calls", "delivery"),
                stage_order=80,
            ),
            ArchitectureLayer(
                "quartermaster",
                "Quartermaster",
                "backend.arche.quartermaster",
                "Decides resource posture before cognition routing.",
                owns=("resource budget posture", "free-first policy", "paid escalation permission", "emergency escalation permission", "admin override posture"),
                does_not_own=("model execution", "model ranking", "final route selection", "delivery"),
                stage_order=85,
            ),
            ArchitectureLayer(
                "freemap",
                "FREEMAP",
                "freemap",
                "Maintains human-reviewed model field notes and category routing hints.",
                owns=("model profile artifacts", "human-reviewed catalog", "category model preferences"),
                does_not_own=("autonomous catalog edits", "trust authorization", "model execution"),
                stage_order=87,
                metadata={"human_review_required": True},
            ),
            ArchitectureLayer(
                "routing_bridge",
                "Routing Bridge",
                "backend.arche.routing_bridge",
                "Connects Quartermaster resource posture to FREEMAP category choice and TRUST Balancer policy.",
                owns=("quartermaster/freemap/trust trace", "one-request routing policy assembly"),
                does_not_own=("model generation", "catalog curation", "delivery"),
                stage_order=89,
            ),
            ArchitectureLayer(
                "trust_balancer",
                "TRUST Balancer",
                "backend.arche.trust_balancer",
                "Carries cognition routing decisions around cost, latency, consequence, attention load, and trust tempo.",
                owns=("cognition route containers", "routing request", "routing decision trace"),
                does_not_own=("model generation", "delivery", "governance", "relationship rupture recovery"),
                stage_order=90,
            ),
            ArchitectureLayer(
                "model",
                "Model Interface",
                "backend.arche.model",
                "Receives constrained model request and returns candidate response containers.",
                owns=("model request", "model result", "model trace"),
                does_not_own=("provider selection", "API calls", "delivery shaping"),
                stage_order=100,
            ),
            ArchitectureLayer(
                "delivery_trace",
                "Delivery Trace Compatibility",
                "backend.arche.delivery",
                "Carries older inert delivery trace containers for full-turn trace compatibility.",
                owns=("candidate response trace", "delivery plan trace", "delivered expression trace"),
                does_not_own=("active pacing decision", "active expression gating", "generation"),
                stage_order=108,
                metadata={"compatibility_layer": True},
            ),
            ArchitectureLayer(
                "delivery_room",
                "Delivery Room",
                "backend.arche.delivery_room",
                "Prepares, paces, gates, caches, resumes, suppresses, or expresses model output before user delivery.",
                owns=("midwife envelope", "pacing decision", "expression gate decision", "interruption handling", "partial response caching"),
                does_not_own=("generation", "governance", "archive learning"),
                stage_order=110,
            ),
            ArchitectureLayer(
                "cooling_manager",
                "Cooling Manager",
                "behavior.cooling_manager",
                "Prevents trust-zero relationship rupture from becoming permanent emotional deadlock.",
                owns=("trust-zero cooling timestamp", "cooling expiration", "minimum repairable trust floor"),
                does_not_own=("cognition route selection", "state/mode authority", "memory erasure"),
                stage_order=115,
                metadata={"currently_orphaned": True, "integration_required": True},
            ),
            ArchitectureLayer(
                "seeds",
                "Asynchronous Seeds",
                "backend.arche.seeds",
                "Carries persistent cognitive seed, evidence, lifecycle event, and seed trace containers.",
                owns=("seed containers", "seed evidence", "seed lifecycle events"),
                does_not_own=("monitoring", "promotion logic", "archive writes"),
                stage_order=120,
            ),
            ArchitectureLayer(
                "archive",
                "Archive + Trainers",
                "backend.arche.archive",
                "Carries outcomes, trainer signals, failed paths, and archive snapshots.",
                owns=("outcome records", "trainer signals", "failed paths", "archive snapshots"),
                does_not_own=("storage writes", "model training", "behavior"),
                stage_order=130,
            ),
            ArchitectureLayer(
                "turn_trace",
                "Full Turn Trace",
                "backend.arche.turn_trace",
                "Provides the operator-visible spine for one engine-facing moment.",
                owns=("full turn trace", "tribunal trace placeholder"),
                does_not_own=("pipeline execution", "calculation", "behavior"),
                stage_order=140,
            ),
            ArchitectureLayer(
                "cartridge",
                "Cartridge Descriptor",
                "backend.arche.cartridge",
                "Defines first-class cartridge descriptors and cartridge governance profiles.",
                owns=("cartridge identity container", "cartridge governance profile"),
                does_not_own=("engine governance floor", "execution", "model calls"),
                stage_order=150,
            ),
        ],
        notes=[
            "Cartridges do not change the constitutional floor; they change the room built above it.",
            "The response is not the persistent artifact; the seed is.",
            "State is posture. Mode is authority. Neither is personality.",
            "The Lords deliberate. The Tribunal arbitrates. The COREdinator acts.",
            "Quartermaster decides resource posture before FREEMAP and TRUST.",
            "FREEMAP catalog edits require human review.",
            "Delivery Room active primitives live in backend.arche.delivery_room; backend.arche.delivery remains a trace compatibility layer.",
            "Cooling Manager exists but still requires integration into relationship trust ownership.",
        ],
    )
