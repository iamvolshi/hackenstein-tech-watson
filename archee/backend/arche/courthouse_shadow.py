"""
COURTHOUSE SHADOW scaffold for ARCHEngine.

Ported from the Brunel demo courthouse prototype and adapted to the new
ARCHEngine packet-family and event-bus foundations.

This module is observational and structural. It may assemble a trace, but it is
not the production behavior path. It does not call an LLM, mutate memory, or
send user-visible output.

Brunel prototype doctrine preserved:

Agents gather ingredients.
Memory Manager provides pantry/history.
Whisperers add old-pattern pressure.
Core cooks a candidate response.
Courthouse authorizes the behavioral envelope.
Output Gate performs deterministic final checks.
SYS64 records compact state/control evidence.
OUT128 opens the consequence record.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4

from .audit import AuditAspect, AuditJudgment, create_audit_observation, create_audit_record
from .event_bus import EngineEvent, EventBus
from .packet import CONF256Packet, OUT128Packet, SYS64Packet


COURTHOUSE_SHADOW_VERSION = "0.1.0"


class ShadowState(str, Enum):
    BASELINE = "baseline"
    WARM = "warm"
    FOCUSED = "focused"
    GUARDED = "guarded"
    CONCERNED = "concerned"


class ShadowMode(str, Enum):
    CONVERSATION = "conversation"
    RELATIONAL = "relational"
    TECHNICAL = "technical"
    SENTINEL = "sentinel"


@dataclass(slots=True)
class ShadowSignal:
    """One judgment-engine signal captured for audit."""

    agent_id: str
    value: float
    confidence: float
    flags: list[str] = field(default_factory=list)
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ShadowMemoryFragment:
    """Memory evidence admitted into the shadow trace."""

    topic: str
    text: str
    weight: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ShadowWhisper:
    """Whisperer pressure captured for audit."""

    name: str
    pressure: float
    note: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class IngredientBasket:
    """The evidence basket for one candidate behavior."""

    packet_id: str
    user_input_summary: str
    signals: list[ShadowSignal] = field(default_factory=list)
    memories: list[ShadowMemoryFragment] = field(default_factory=list)
    whispers: list[ShadowWhisper] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def signal(self, agent_id: str) -> ShadowSignal:
        found = next((signal for signal in self.signals if signal.agent_id == agent_id), None)
        if found is None:
            return ShadowSignal(agent_id=agent_id, value=0.0, confidence=0.0, note="missing signal")
        return found

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CandidateEnvelope:
    """Behavioral envelope candidate before Courthouse authorization."""

    packet_id: str
    requested_state: str
    requested_mode: str
    rationale: str
    risk_score: float = 0.0
    trust_score: float = 0.0
    coherence_score: float = 0.0
    confidence_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CourthouseVerdict:
    """Authorized behavioral envelope and restrictions."""

    authorized: bool
    state: str
    mode: str
    restrictions: list[str] = field(default_factory=list)
    judge_notes: dict[str, str] = field(default_factory=dict)
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class OutputGateResult:
    """Deterministic expression gate result."""

    passed: bool
    blocked_reason: str | None = None
    restrictions_applied: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CourthouseShadowTrace:
    """Complete operator-visible shadow record for one turn."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    turn_id: str = field(default_factory=lambda: str(uuid4()))
    basket: IngredientBasket | None = None
    candidate: CandidateEnvelope | None = None
    verdict: CourthouseVerdict | None = None
    output_gate: OutputGateResult | None = None
    sys64: SYS64Packet | None = None
    conf256: CONF256Packet | None = None
    out128: OUT128Packet | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ShadowCourthouse:
    """Authorize or restrict a candidate behavioral envelope."""

    def judge(self, candidate: CandidateEnvelope) -> CourthouseVerdict:
        notes: dict[str, str] = {}
        restrictions: list[str] = []

        if candidate.risk_score > 0.65:
            notes["SENTINEL"] = "Risk elevated. Sentinel posture authorized."
            restrictions.append("tighten_expression")
            state = ShadowState.GUARDED.value
            mode = ShadowMode.SENTINEL.value
        else:
            notes["SENTINEL"] = "No major risk escalation required."
            restrictions.append("standard_safety")
            state = candidate.requested_state
            mode = candidate.requested_mode

        if candidate.trust_score > 0.4:
            notes["EMPATH"] = "Relational pressure present. Keep the user recognized, not managed."
            restrictions.append("preserve_relational_tone")
        else:
            notes["EMPATH"] = "No special relational handling required."
            restrictions.append("neutral_tone_ok")

        if candidate.coherence_score < 0.2 and candidate.requested_mode == ShadowMode.TECHNICAL.value:
            notes["ARBITER"] = "Not enough coherence for technical posture. Downgrade."
            return CourthouseVerdict(
                authorized=True,
                state=ShadowState.BASELINE.value,
                mode=ShadowMode.CONVERSATION.value,
                restrictions=[*restrictions, "avoid_false_precision"],
                judge_notes=notes,
                reason="Technical mode lacked enough coherence.",
            )

        notes["ARBITER"] = "Candidate is coherent enough for requested envelope."
        return CourthouseVerdict(
            authorized=True,
            state=state,
            mode=mode,
            restrictions=restrictions,
            judge_notes=notes,
            reason="Authorized with restrictions.",
        )


class ShadowOutputGate:
    """Static final-expression gate for shadow audit.

    This gate records whether deterministic rules would object. It does not
    rewrite or emit user-visible output.
    """

    BLOCK_TERMS = (
        "system prompt",
        "private key",
        "internal architecture secret",
    )

    def inspect(self, candidate_summary: str, verdict: CourthouseVerdict) -> OutputGateResult:
        if not verdict.authorized:
            return OutputGateResult(False, "Courthouse did not authorize output.", [])

        lowered = candidate_summary.lower()
        for term in self.BLOCK_TERMS:
            if term in lowered:
                return OutputGateResult(False, f"Blocked by static output rule: {term}", verdict.restrictions)

        return OutputGateResult(True, restrictions_applied=verdict.restrictions)


class CourthouseShadow:
    """Observational courthouse shadow runner."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus or EventBus()
        self.courthouse = ShadowCourthouse()
        self.output_gate = ShadowOutputGate()
        self.traces: list[CourthouseShadowTrace] = []

    def observe(
        self,
        *,
        packet_id: str,
        user_input_summary: str = "",
        signals: list[ShadowSignal] | None = None,
        memories: list[ShadowMemoryFragment] | None = None,
        whispers: list[ShadowWhisper] | None = None,
        candidate: CandidateEnvelope | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> CourthouseShadowTrace:
        """Build a complete shadow trace for one behavioral candidate."""
        turn_id = str(uuid4())
        basket = IngredientBasket(
            packet_id=packet_id,
            user_input_summary=user_input_summary[:160],
            signals=signals or [],
            memories=memories or [],
            whispers=whispers or [],
            metadata=metadata or {},
        )

        candidate = candidate or self._candidate_from_basket(packet_id, basket)
        verdict = self.courthouse.judge(candidate)
        output_gate = self.output_gate.inspect(candidate.rationale, verdict)

        sys64 = SYS64Packet(
            packet_id=packet_id,
            state=verdict.state,
            mode=verdict.mode,
            attention_priority=self._attention_priority(candidate),
            risk_score=candidate.risk_score,
            trust_score=candidate.trust_score,
            confidence_score=candidate.confidence_score,
            novelty_score=basket.signal("perception").value,
            contradiction_score=0.0,
            memory_hit_score=basket.signal("recall").value or basket.signal("memory").value,
            routing_hint=verdict.mode,
            flags={
                "authorized": verdict.authorized,
                "gate_passed": output_gate.passed,
                "recovery_needed": not output_gate.passed,
            },
        )

        conf256 = CONF256Packet(
            linked_packet_id=packet_id,
            confidence_score=candidate.confidence_score,
            certainty_score=candidate.coherence_score,
            evidence_strength=self._evidence_strength(basket),
            counterevidence_strength=max(0.0, candidate.risk_score - candidate.trust_score),
            source_engines=tuple(signal.agent_id for signal in basket.signals),
            memory_backed=bool(basket.memories),
            needs_review=not output_gate.passed or candidate.risk_score > 0.65,
        )

        out128 = OUT128Packet(
            linked_packet_id=packet_id,
            outcome_class="shadow_pending",
            result="partial",
            risk_delta=0.0,
            trust_delta=0.0,
            confidence_delta=0.0,
            state_delta=verdict.state,
            mode_delta=verdict.mode,
            lesson_candidate=not output_gate.passed,
            recovery_needed=not output_gate.passed,
        )
        sys64.outcome_id = out128.outcome_id

        emitted_events = self._emit_shadow_events(turn_id, packet_id, basket, candidate, verdict, output_gate, sys64, out128)

        trace = CourthouseShadowTrace(
            packet_id=packet_id,
            turn_id=turn_id,
            basket=basket,
            candidate=candidate,
            verdict=verdict,
            output_gate=output_gate,
            sys64=sys64,
            conf256=conf256,
            out128=out128,
            events=emitted_events,
            metadata=metadata or {},
        )
        self.traces.append(trace)
        return trace

    def get_traces(self) -> list[dict[str, Any]]:
        """Return all shadow traces for diagnostics."""
        return [trace.as_dict() for trace in self.traces]

    def audit_record_from_trace(self, trace: CourthouseShadowTrace):
        """Convert a shadow trace into a passive AuditRecord.

        This is a witness export only. It does not alter behavior, rejudge the
        candidate, rerun gates, emit events, write archives, or update history.
        """
        candidate = trace.candidate
        verdict = trace.verdict
        output_gate = trace.output_gate
        out128 = trace.out128

        observations = []
        if candidate is not None:
            observations.extend(
                [
                    create_audit_observation(
                        AuditAspect.RISK,
                        candidate.risk_score,
                        confidence=candidate.confidence_score,
                        reason="Shadow candidate risk score.",
                        source_id=trace.trace_id,
                    ),
                    create_audit_observation(
                        AuditAspect.TRUST,
                        candidate.trust_score,
                        confidence=candidate.confidence_score,
                        reason="Shadow candidate trust score.",
                        source_id=trace.trace_id,
                    ),
                    create_audit_observation(
                        AuditAspect.COHERENCE,
                        candidate.coherence_score,
                        confidence=candidate.confidence_score,
                        reason="Shadow candidate coherence score.",
                        source_id=trace.trace_id,
                    ),
                    create_audit_observation(
                        AuditAspect.CONFIDENCE,
                        candidate.confidence_score,
                        confidence=candidate.confidence_score,
                        reason="Shadow candidate confidence score.",
                        source_id=trace.trace_id,
                    ),
                ]
            )

        if verdict is not None:
            observations.append(
                create_audit_observation(
                    AuditAspect.AUTHORITY,
                    verdict.authorized,
                    confidence=candidate.confidence_score if candidate is not None else 0.0,
                    reason=verdict.reason,
                    source_id=trace.trace_id,
                    metadata={"state": verdict.state, "mode": verdict.mode, "restrictions": list(verdict.restrictions)},
                )
            )

        if output_gate is not None:
            observations.append(
                create_audit_observation(
                    AuditAspect.GATE,
                    output_gate.passed,
                    confidence=candidate.confidence_score if candidate is not None else 0.0,
                    reason=output_gate.blocked_reason or "Output gate passed.",
                    source_id=trace.trace_id,
                    metadata={"restrictions_applied": list(output_gate.restrictions_applied)},
                )
            )

        if out128 is not None:
            observations.append(
                create_audit_observation(
                    AuditAspect.OUTCOME,
                    out128.result,
                    confidence=candidate.confidence_score if candidate is not None else 0.0,
                    reason="Shadow OUT128 consequence record.",
                    source_id=trace.trace_id,
                    metadata={
                        "outcome_class": out128.outcome_class,
                        "recovery_needed": out128.recovery_needed,
                        "lesson_candidate": out128.lesson_candidate,
                    },
                )
            )

        judgment = self._audit_judgment_from_trace(trace)
        return create_audit_record(
            "courthouse shadow accountability trace",
            judgment=judgment,
            behavior_id=trace.turn_id,
            outcome_id=out128.outcome_id if out128 is not None else None,
            observations=observations,
            reason="Passive audit export from CourthouseShadowTrace.",
            metadata={
                "trace_id": trace.trace_id,
                "packet_id": trace.packet_id,
                "source": "courthouse_shadow",
            },
        )

    @staticmethod
    def _audit_judgment_from_trace(trace: CourthouseShadowTrace) -> AuditJudgment:
        verdict = trace.verdict
        output_gate = trace.output_gate
        candidate = trace.candidate

        if verdict is None or output_gate is None:
            return AuditJudgment.INCONCLUSIVE
        if not verdict.authorized or not output_gate.passed:
            return AuditJudgment.UNJUSTIFIED
        if candidate is not None and candidate.risk_score > 0.65:
            return AuditJudgment.QUESTIONABLE
        return AuditJudgment.JUSTIFIED

    def _candidate_from_basket(self, packet_id: str, basket: IngredientBasket) -> CandidateEnvelope:
        threat = basket.signal("threat").value
        social = basket.signal("social").value
        reason = basket.signal("reason").value
        memory = basket.signal("recall").value or basket.signal("memory").value
        confidence = max((signal.confidence for signal in basket.signals), default=0.0)

        if threat > 0.6:
            state, mode = ShadowState.GUARDED.value, ShadowMode.SENTINEL.value
        elif reason > 0.55:
            state, mode = ShadowState.FOCUSED.value, ShadowMode.TECHNICAL.value
        elif social > 0.45 or memory > 0.45:
            state, mode = ShadowState.WARM.value, ShadowMode.RELATIONAL.value
        else:
            state, mode = ShadowState.BASELINE.value, ShadowMode.CONVERSATION.value

        return CandidateEnvelope(
            packet_id=packet_id,
            requested_state=state,
            requested_mode=mode,
            rationale="Shadow candidate assembled from live signals, memory fragments, and whisperer pressure.",
            risk_score=threat,
            trust_score=social,
            coherence_score=max(reason, memory),
            confidence_score=confidence,
        )

    def _emit_shadow_events(
        self,
        turn_id: str,
        packet_id: str,
        basket: IngredientBasket,
        candidate: CandidateEnvelope,
        verdict: CourthouseVerdict,
        output_gate: OutputGateResult,
        sys64: SYS64Packet,
        out128: OUT128Packet,
    ) -> list[dict[str, Any]]:
        event_payloads = (
            EngineEvent("packet.created", packet_id=packet_id, source="courthouse_shadow", stage="shadow", payload={"turn_id": turn_id}),
            EngineEvent("tribunal.vote_cast", packet_id=packet_id, source="courthouse_shadow", stage="tribunal", payload=verdict.as_dict()),
            EngineEvent("trust.route_requested", packet_id=packet_id, source="courthouse_shadow", stage="trust_balancer", payload={"routing_hint": sys64.routing_hint}),
            EngineEvent("archive.lesson_candidate", packet_id=packet_id, source="courthouse_shadow", stage="archive", payload={"outcome_id": out128.outcome_id, "lesson_candidate": out128.lesson_candidate}),
        )
        emitted: list[dict[str, Any]] = []
        for event in event_payloads:
            receipt = self.event_bus.publish(event)
            emitted.append({"event": event.as_dict(), "receipt": receipt.as_dict()})
        return emitted

    @staticmethod
    def _attention_priority(candidate: CandidateEnvelope) -> int:
        return int(max(candidate.risk_score, candidate.trust_score, candidate.coherence_score) * 100)

    @staticmethod
    def _evidence_strength(basket: IngredientBasket) -> float:
        signal_strength = sum(signal.value * signal.confidence for signal in basket.signals)
        memory_strength = sum(memory.weight for memory in basket.memories)
        whisper_strength = sum(whisper.pressure for whisper in basket.whispers)
        return round(min((signal_strength + memory_strength + whisper_strength) / 6.0, 1.0), 4)
