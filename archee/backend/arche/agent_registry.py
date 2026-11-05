"""
Inert Agent Registry scaffold for ARCHEngine.

The Agent Registry gives engine modules stable identities, declared roles, and
capability metadata. It does not create swarms, execute agents, or decide
behavior.

No agent zoo. No hype. Just names, responsibilities, costs, priorities, and
traceable influence surfaces.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


AGENT_REGISTRY_VERSION = "0.1.0"

AGENT_KINDS = (
    "broker",
    "sniffer",
    "triage",
    "judgment_engine",
    "whisperer",
    "tribunal_member",
    "state_mode",
    "core",
    "trust_balancer",
    "delivery",
    "archive",
    "seed_worker",
    "tool_adapter",
    "observer",
)

DEFAULT_FOUNDATION_AGENTS = (
    "packet_broker",
    "language_layer",
    "novelty_sniffer",
    "memory_hit_sniffer",
    "contradiction_sniffer",
    "triage",
    "perception_engine",
    "recall_engine",
    "reason_engine",
    "threat_engine",
    "social_engine",
    "reward_engine",
    "ego_whisperer",
    "novelty_whisperer",
    "drift_whisperer",
    "sentinel",
    "empath",
    "arbiter",
    "state_mode_selector",
    "core",
    "trust_balancer",
    "delivery_room",
    "metronome",
    "midwife",
    "expression_gate",
    "archive",
    "courthouse_shadow",
)


@dataclass(slots=True)
class AgentDescriptor:
    """Stable identity and declared capability for an ARCHE module."""

    agent_id: str
    name: str
    kind: str
    stage: str | None = None
    role: str = ""
    capabilities: tuple[str, ...] = ()
    listens_to: tuple[str, ...] = ()
    emits: tuple[str, ...] = ()
    priority: int = 0
    cost_weight: float = 0.0
    latency_weight: float = 0.0
    confidence_floor: float = 0.0
    veto_power: bool = False
    enabled: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable agent descriptor."""
        return asdict(self)


@dataclass(slots=True)
class AgentRegistrationReceipt:
    """Receipt for agent registry changes."""

    agent_id: str
    action: str
    accepted: bool = True
    reason: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable registration receipt."""
        return asdict(self)


class AgentRegistry:
    """Minimal in-memory registry for ARCHE modules.

    The registry is descriptive. It does not call modules or grant authority.
    Authority remains with Tribunal, State/Mode selection, governance, and Core.
    """

    def __init__(self) -> None:
        self._agents: dict[str, AgentDescriptor] = {}
        self.receipts: list[AgentRegistrationReceipt] = []

    def register(self, descriptor: AgentDescriptor) -> AgentRegistrationReceipt:
        """Register or replace one agent descriptor."""
        action = "updated" if descriptor.agent_id in self._agents else "registered"
        self._agents[descriptor.agent_id] = descriptor
        receipt = AgentRegistrationReceipt(agent_id=descriptor.agent_id, action=action)
        self.receipts.append(receipt)
        return receipt

    def disable(self, agent_id: str, *, reason: str | None = None) -> AgentRegistrationReceipt:
        """Disable an agent descriptor without deleting it."""
        descriptor = self._agents.get(agent_id)
        if descriptor is None:
            receipt = AgentRegistrationReceipt(
                agent_id=agent_id,
                action="disable_failed",
                accepted=False,
                reason="agent_not_found",
            )
            self.receipts.append(receipt)
            return receipt
        descriptor.enabled = False
        receipt = AgentRegistrationReceipt(agent_id=agent_id, action="disabled", reason=reason)
        self.receipts.append(receipt)
        return receipt

    def enable(self, agent_id: str, *, reason: str | None = None) -> AgentRegistrationReceipt:
        """Enable an existing agent descriptor."""
        descriptor = self._agents.get(agent_id)
        if descriptor is None:
            receipt = AgentRegistrationReceipt(
                agent_id=agent_id,
                action="enable_failed",
                accepted=False,
                reason="agent_not_found",
            )
            self.receipts.append(receipt)
            return receipt
        descriptor.enabled = True
        receipt = AgentRegistrationReceipt(agent_id=agent_id, action="enabled", reason=reason)
        self.receipts.append(receipt)
        return receipt

    def get(self, agent_id: str) -> AgentDescriptor | None:
        """Return an agent descriptor by id."""
        return self._agents.get(agent_id)

    def list_agents(self, *, enabled_only: bool = False) -> list[dict[str, Any]]:
        """Return registered agents for operator-visible diagnostics."""
        agents = self._agents.values()
        if enabled_only:
            agents = [agent for agent in agents if agent.enabled]
        return [agent.as_dict() for agent in agents]

    def list_by_stage(self, stage: str, *, enabled_only: bool = True) -> list[dict[str, Any]]:
        """Return registered agents for one pipeline stage."""
        matches = [agent for agent in self._agents.values() if agent.stage == stage]
        if enabled_only:
            matches = [agent for agent in matches if agent.enabled]
        return [agent.as_dict() for agent in matches]

    def get_receipts(self) -> list[dict[str, Any]]:
        """Return registration receipts."""
        return [receipt.as_dict() for receipt in self.receipts]


def build_foundation_registry() -> AgentRegistry:
    """Create a foundation registry with ARCHE's known bootstrap modules."""
    registry = AgentRegistry()
    foundation_descriptors = (
        AgentDescriptor(
            agent_id="packet_broker",
            name="Packet Broker",
            kind="broker",
            stage="packet_broker",
            role="Normalize observed input into engine-facing packets without interpreting meaning.",
            capabilities=("observe", "normalize", "timestamp", "packetize"),
            emits=("packet.created",),
            priority=100,
        ),
        AgentDescriptor(
            agent_id="perception_engine",
            name="PERCEPTION",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Interpret observable structure and perceptual evidence.",
            capabilities=("perception_signal", "structure_signal"),
            listens_to=("packet.created", "novelty.detected"),
            emits=("tribunal.vote_cast",),
            priority=80,
        ),
        AgentDescriptor(
            agent_id="recall_engine",
            name="RECALL",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Evaluate memory hits, misses, and continuity evidence.",
            capabilities=("memory_signal", "continuity_signal"),
            listens_to=("memory.hit", "memory.miss"),
            emits=("tribunal.vote_cast",),
            priority=80,
        ),
        AgentDescriptor(
            agent_id="reason_engine",
            name="REASON",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Evaluate reasoning structure and candidate coherence.",
            capabilities=("reason_signal", "coherence_signal"),
            listens_to=("packet.created", "contradiction.detected"),
            emits=("tribunal.vote_cast",),
            priority=80,
        ),
        AgentDescriptor(
            agent_id="threat_engine",
            name="THREAT",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Evaluate threat, manipulation, escalation, and safety pressure.",
            capabilities=("threat_signal", "safety_signal"),
            listens_to=("threat.flagged",),
            emits=("tribunal.vote_cast",),
            priority=90,
            veto_power=True,
        ),
        AgentDescriptor(
            agent_id="social_engine",
            name="SOCIAL",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Evaluate relational, tone, context, and social meaning.",
            capabilities=("social_signal", "relationship_signal"),
            listens_to=("social.shift",),
            emits=("tribunal.vote_cast",),
            priority=75,
        ),
        AgentDescriptor(
            agent_id="reward_engine",
            name="REWARD",
            kind="judgment_engine",
            stage="judgment_engines",
            role="Evaluate value, usefulness, progress, and reinforcement signals.",
            capabilities=("reward_signal", "progress_signal"),
            listens_to=("reward.signal",),
            emits=("tribunal.vote_cast",),
            priority=70,
        ),
        AgentDescriptor(
            agent_id="sentinel",
            name="SENTINEL",
            kind="tribunal_member",
            stage="tribunal",
            role="Tribunal member for threat and perception authority.",
            capabilities=("admissibility", "safety_veto"),
            listens_to=("tribunal.vote_cast",),
            veto_power=True,
            priority=100,
        ),
        AgentDescriptor(
            agent_id="empath",
            name="EMPATH",
            kind="tribunal_member",
            stage="tribunal",
            role="Tribunal member for social and reward authority.",
            capabilities=("social_admissibility", "relational_pressure"),
            listens_to=("tribunal.vote_cast",),
            priority=90,
        ),
        AgentDescriptor(
            agent_id="arbiter",
            name="ARBITER",
            kind="tribunal_member",
            stage="tribunal",
            role="Tribunal member for memory and reason authority.",
            capabilities=("coherence_admissibility", "memory_reason_balance"),
            listens_to=("tribunal.vote_cast",),
            priority=90,
        ),
        AgentDescriptor(
            agent_id="courthouse_shadow",
            name="COURTHOUSE SHADOW",
            kind="observer",
            stage="observer",
            role="Observe and record traceable behavioral influence without deciding behavior.",
            capabilities=("audit", "trace", "decision_record"),
            listens_to=("packet.created", "tribunal.vote_cast", "trust.route_requested"),
            priority=100,
        ),
    )
    for descriptor in foundation_descriptors:
        registry.register(descriptor)
    return registry
