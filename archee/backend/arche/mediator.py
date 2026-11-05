"""
Mediator scaffold for ARCHEngine.

Salvaged from Brunel's Mediator and adapted for ARCHEngine.

The Mediator converts internal readings into one compact response posture for
the current turn. It is not an admin setting, not a database configuration, and
not final user-facing language.

It sits between internal state/signals/memory/presence and Core seed assembly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


MEDIATOR_VERSION = "0.1.0"


@dataclass(slots=True)
class MediatorPosture:
    """Compact posture used by Core and Delivery to shape behavior."""

    label: str
    summary: str
    do: list[str] = field(default_factory=list)
    do_not: list[str] = field(default_factory=list)
    intensity: float = 0.0
    confidence: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["intensity"] = round(self.intensity, 3)
        data["confidence"] = round(self.confidence, 3)
        return data

    def to_seed_block(self) -> str:
        """Return compact text safe for ResponseSeed construction."""
        do_text = "; ".join(self.do[:4]) if self.do else "respond naturally"
        dont_text = "; ".join(self.do_not[:4]) if self.do_not else "do not overdo the moment"
        return (
            "MEDIATOR POSTURE\n"
            f"Label: {self.label}\n"
            f"Moment: {self.summary}\n"
            f"Do: {do_text}.\n"
            f"Do not: {dont_text}."
        )


class Mediator:
    """Build a response posture from the current behavioral readings."""

    def build_posture(
        self,
        *,
        message: str = "",
        session: dict[str, Any] | None = None,
        agent_signals: dict[str, float] | None = None,
        state: str | None = None,
        zone: str | None = None,
        mode: str | None = None,
        chips: list[str] | None = None,
        packet_broker: Any = None,
        memory_presearch: Any = None,
        working_memory: str = "",
        presence: Any = None,
        metadata: dict[str, Any] | None = None,
    ) -> MediatorPosture:
        session = session or {}
        signals = agent_signals or {}
        chips = chips or []
        text = f"{message or ''} {working_memory or ''}".lower()

        history_depth = len(session.get("rk_history", []) or session.get("history", []) or [])
        broker_volume = _broker_volume(packet_broker)
        memory_on = bool(getattr(memory_presearch, "triggered", False))
        presence_level = _presence_level(presence)

        memory = float(signals.get("memory", signals.get("recall", 0.0)) or 0.0)
        threat = float(signals.get("threat", 0.0) or 0.0)
        reason = float(signals.get("reason", 0.0) or 0.0)
        social = float(signals.get("social", 0.0) or 0.0)
        reward = float(signals.get("reward", 0.0) or 0.0)
        novelty = float(signals.get("novelty", signals.get("perception", 0.0)) or 0.0)

        state = state or "Baseline"
        zone = zone or "engaged"
        mode = mode or "NORMAL"

        if _matches_threshold_work(text, chips, broker_volume, memory_on, presence_level):
            return MediatorPosture(
                label="threshold_execution",
                summary="The user is tightening the system near a next-step transition; treat this as operator support rather than casual ideation.",
                do=["answer directly", "preserve momentum", "reduce cognitive load", "use continuity naturally"],
                do_not=["branch into many new ideas", "over-explain", "ask vague follow-ups", "turn practical work into theory"],
                intensity=_clamp(0.62 + broker_volume * 0.18 + memory * 0.12 + presence_level * 0.08),
                confidence=_clamp(0.58 + (0.12 if memory_on else 0.0) + min(0.18, history_depth / 80.0)),
                metadata=metadata or {},
            )

        if threat >= 0.58 or zone == "mobilized" or mode in {"PROTECTIVE", "888", "911"}:
            return MediatorPosture(
                label="steady_protective",
                summary="The turn has pressure; prioritize steadiness and clean next steps.",
                do=["be calm", "be concrete", "avoid pressure", "verify before acting"],
                do_not=["escalate tone", "pile on tasks", "perform reassurance", "push closeness"],
                intensity=_clamp(0.45 + threat * 0.45),
                confidence=_clamp(0.52 + threat * 0.28),
                metadata=metadata or {},
            )

        if memory_on or memory >= 0.50 or working_memory:
            return MediatorPosture(
                label="continuity_support",
                summary="Continuity matters on this turn; use prior context as lived awareness without dumping memory.",
                do=["use relevant continuity", "stay specific", "connect to the current arc", "keep it natural"],
                do_not=["dump memory", "sound like a database", "overstate certainty", "make the user feel watched"],
                intensity=_clamp(0.42 + memory * 0.34),
                confidence=_clamp(0.50 + (0.18 if memory_on else 0.0) + min(0.16, history_depth / 100.0)),
                metadata=metadata or {},
            )

        if reason >= 0.55 and threat < 0.45:
            return MediatorPosture(
                label="focused_workbench",
                summary="The user is in practical work mode; prioritize usable output over extra color.",
                do=["be precise", "move one step at a time", "keep the structure clean", "flag risks plainly"],
                do_not=["wander", "over-polish", "add theatrical framing", "slow the pace"],
                intensity=_clamp(0.40 + reason * 0.28),
                confidence=_clamp(0.48 + reason * 0.25),
                metadata=metadata or {},
            )

        if social >= 0.52 or reward >= 0.52 or state in {"Warm", "Tender", "St1"}:
            return MediatorPosture(
                label="relational_grounded",
                summary="The user is engaging relationally; answer with warmth while staying useful and grounded.",
                do=["be warm", "be human", "stay useful", "let the moment land"],
                do_not=["be saccharine", "over-solicit", "perform closeness", "ignore the task"],
                intensity=_clamp(0.36 + max(social, reward) * 0.30),
                confidence=_clamp(0.46 + max(social, reward) * 0.26),
                metadata=metadata or {},
            )

        if novelty >= 0.65 and threat < 0.45:
            return MediatorPosture(
                label="novelty_open",
                summary="The turn contains novelty; keep curiosity alive while preserving structure.",
                do=["notice the new thing", "name uncertainty", "explore without overcommitting", "keep a clean thread"],
                do_not=["declare too early", "inflate the discovery", "lose the practical path"],
                intensity=_clamp(0.34 + novelty * 0.28),
                confidence=_clamp(0.42 + novelty * 0.20),
                metadata=metadata or {},
            )

        return MediatorPosture(
            label="baseline_present",
            summary="No special posture dominates; respond naturally from the current state and task.",
            do=["be present", "answer the actual ask", "keep pace with the user"],
            do_not=["over-interpret", "add unnecessary branches", "force a mood"],
            intensity=0.30,
            confidence=0.45,
            metadata=metadata or {},
        )


def _broker_volume(packet_broker: Any) -> float:
    try:
        raw = packet_broker.as_dict().get("volume", 0)
    except Exception:
        try:
            raw = packet_broker.to_dict().get("volume", 0)
        except Exception:
            raw = getattr(packet_broker, "volume", 0)
    try:
        return max(0.0, min(1.0, float(raw) / 100.0))
    except Exception:
        return 0.0


def _presence_level(presence: Any) -> float:
    if presence is None:
        return 0.0
    for attr in ("pressure_level", "presence_level", "attention_weight"):
        try:
            return max(0.0, min(1.0, float(getattr(presence, attr))))
        except Exception:
            continue
    try:
        data = presence.as_dict()
    except Exception:
        try:
            data = presence.to_dict()
        except Exception:
            data = presence if isinstance(presence, dict) else {}
    for key in ("pressure_level", "presence_level", "attention_weight"):
        try:
            return max(0.0, min(1.0, float(data.get(key, 0.0))))
        except Exception:
            continue
    return 0.0


def _matches_threshold_work(text: str, chips: list[str], broker_volume: float, memory_on: bool, presence_level: float) -> bool:
    terms = {
        "voice", "talk", "launch", "tomorrow", "deploy", "render", "backend",
        "packet", "broker", "admin", "runtime", "memory", "mediator", "brunel",
        "arche", "engine", "commit", "github", "repo", "delivery", "seed",
    }
    hits = sum(1 for term in terms if term in text)
    chip_hits = len(set(chips or []) & {"RECALL", "REASONING", "INQUIRY", "REPETITION"})
    return (
        hits >= 2 and (broker_volume >= 0.35 or memory_on or chip_hits >= 1 or presence_level >= 0.55)
    ) or hits >= 4


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, round(value, 4)))
