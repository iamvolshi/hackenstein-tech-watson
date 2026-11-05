"""Typed immutable CognitiveSnapshot for replay comparison and fingerprinting.

This module separates *semantic* result from *incidental* runtime metadata.
Every field here is part of the determinism contract.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from .cognitive_constants import (
    COGNITIVE_SNAPSHOT_VERSION,
    FINGERPRINT_FLOAT_DECIMALS,
    FINGERPRINT_VERSION,
    PRESSURE_QUANTIZE_DECIMALS,
)
from .communication_state_transition import TransitionDecision
from .governance import TribunalVerdict
from .hounds.base import HoundResult
from .lord_runtime.investigation import LordFindings, LordFinding
from .pressure import PressureStack
from .signals import Signal, SignalBatch
from .turn_trace import FullTurnTrace
from .whisperers import WhispererField


@dataclass(frozen=True, slots=True)
class ObservationSnapshot:
    """Semantic observation fields — no packet_id, no timestamps."""

    hound_bitfield_value: int
    """Canonical 64-bit integer of all hound bit positions."""
    user_text: str
    """The raw user text (included for fingerprint completeness)."""


@dataclass(frozen=True, slots=True)
class HoundResultSnapshot:
    """Immutable hound result for replay comparison."""

    name: str
    domain: str
    bit_position: int
    version: str
    detected: bool


@dataclass(frozen=True, slots=True)
class SignalSnapshot:
    """Immutable signal for replay comparison — no timestamp."""

    source_domain: str
    signal_type: str
    weight: float
    confidence: float
    source_id: str
    evidence: str | None


@dataclass(frozen=True, slots=True)
class PressureSnapshot:
    """Immutable pressure packet for replay comparison — no pressure_id, no created_ts."""

    domain: str
    value: float
    confidence: float
    admissible: bool
    source: str


@dataclass(frozen=True, slots=True)
class WhispererFieldSnapshot:
    """Immutable whisperer field for replay comparison."""

    packet_id: str | None = None
    ego_resistance: float = 0.0
    novelty_pressure: float = 0.0
    drift_pressure: float = 0.0
    signal_count: int = 0


@dataclass(frozen=True, slots=True)
class TribunalVerdictSnapshot:
    """Immutable tribunal verdict for replay comparison — no packet_id, no created_ts."""

    admissible: bool | None = None
    selected_state: str | None = None
    selected_mode: str | None = None
    member_identities: tuple[str, ...] = ()
    """Ordered list of member identity strings (e.g. 'state_mode_authority', 'ego')."""
    state_authorized: bool = False
    forced_transition: bool = False
    consensus_level: int = 0


@dataclass(frozen=True, slots=True)
class TransitionSnapshot:
    """Immutable transition decision for replay comparison."""

    from_state_id: str
    """CommunicationStateDefinition.state_id (readable name, e.g. 'grounded_anchor')."""
    from_canonical_slot: str
    """CommunicationStateDefinition.canonical_slot (e.g. 'St0')."""
    to_state_id: str
    """CommunicationStateDefinition.state_id (readable name, e.g. 'compassionate_challenger')."""
    to_canonical_slot: str
    """CommunicationStateDefinition.canonical_slot (e.g. 'St5')."""
    disposition: str
    support_score: float
    opposition_score: float
    margin: float
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LordFindingSnapshot:
    """Immutable Lord finding for replay comparison."""

    lord_id: str
    subject: str
    lifecycle_stage: str
    confidence: float
    weight: float
    supporting_count: int
    challenging_count: int
    total_evidence: int
    finding: str | None = None


@dataclass(frozen=True, slots=True)
class LordFindingsSnapshot:
    """Immutable snapshot of all Lord findings for one turn."""

    version: int
    findings: tuple[LordFindingSnapshot, ...] = ()
    investigation_count: int = 0
    active_investigation_count: int = 0
    concluded_count: int = 0


@dataclass(frozen=True, slots=True)
class StageDispositionSnapshot:
    """One stage disposition, ordered by pipeline position."""

    stage: str
    disposition: str


def _quantize(value: float, decimals: int = PRESSURE_QUANTIZE_DECIMALS) -> float:
    return round(value, decimals)


def _build_hound_snapshot(r: HoundResult) -> HoundResultSnapshot:
    return HoundResultSnapshot(
        name=r.name,
        domain=r.domain,
        bit_position=r.bit_position,
        version=r.version,
        detected=r.detected,
    )


def _build_signal_snapshot(s: Signal) -> SignalSnapshot:
    return SignalSnapshot(
        source_domain=s.source_domain,
        signal_type=s.signal_type,
        weight=_quantize(s.weight),
        confidence=_quantize(s.confidence),
        source_id=s.source_id,
        evidence=s.evidence,
    )


def _build_pressure_snapshot(p: Any) -> PressureSnapshot:
    return PressureSnapshot(
        domain=p.domain or "unknown",
        value=_quantize(p.value),
        confidence=_quantize(p.confidence),
        admissible=bool(p.admissible),
        source=getattr(p, "source", "unknown"),
    )


def _build_whisperer_snapshot(field: WhispererField) -> WhispererFieldSnapshot:
    return WhispererFieldSnapshot(
        packet_id=field.packet_id,
        ego_resistance=_quantize(field.ego.resistance),
        novelty_pressure=_quantize(field.novelty.novelty_pressure),
        drift_pressure=_quantize(field.drift.drift_pressure),
        signal_count=len(field.signals),
    )


def _build_lord_finding_snapshot(f: LordFinding) -> LordFindingSnapshot:
    return LordFindingSnapshot(
        lord_id=f.lord_id,
        subject=f.subject,
        lifecycle_stage=f.lifecycle_stage,
        confidence=_quantize(f.confidence),
        weight=_quantize(f.weight),
        supporting_count=f.supporting_count,
        challenging_count=f.challenging_count,
        total_evidence=f.total_evidence,
        finding=f.finding,
    )


def _build_lord_findings_snapshot(lf: LordFindings) -> LordFindingsSnapshot:
    return LordFindingsSnapshot(
        version=lf.version,
        findings=tuple(_build_lord_finding_snapshot(f) for f in lf.findings),
        investigation_count=lf.investigation_count,
        active_investigation_count=lf.active_investigation_count,
        concluded_count=lf.concluded_count,
    )


def _build_verdict_snapshot(verdict: TribunalVerdict | None) -> TribunalVerdictSnapshot | None:
    if verdict is None:
        return None
    members = tuple(
        m.member for m in verdict.authority.member_recommendations
    ) if verdict.authority else ()
    return TribunalVerdictSnapshot(
        admissible=verdict.admissible,
        selected_state=verdict.selected_state,
        selected_mode=verdict.selected_mode,
        member_identities=members,
        state_authorized=verdict.authority.state_authorized if verdict.authority else False,
        forced_transition=verdict.authority.forced_transition if verdict.authority else False,
        consensus_level=verdict.authority.consensus_level if verdict.authority else 0,
    )


def _build_transition_snapshot(td: TransitionDecision) -> TransitionSnapshot:
    return TransitionSnapshot(
        from_state_id=td.from_state.state_id,
        from_canonical_slot=td.from_state.canonical_slot,
        to_state_id=td.to_state.state_id,
        to_canonical_slot=td.to_state.canonical_slot,
        disposition=td.disposition.value,
        support_score=_quantize(td.support_score),
        opposition_score=_quantize(td.opposition_score),
        margin=_quantize(td.margin),
        reasons=td.reasons,
    )


def _collect_stage_dispositions(trace: FullTurnTrace) -> tuple[StageDispositionSnapshot, ...]:
    dispositions = trace.metadata.get("stage_dispositions", {})
    # Return in a defined pipeline order
    pipeline_order = [
        "packet",
        "threat_hounds",
        "perception_hounds",
        "reason_hounds",
        "recall_hounds",
        "social_hounds",
        "reward_hounds",
        "lords",
        "signals",
        "pressure",
        "whisperers",
        "tribunal_pressure",
        "tribunal_authority",
        "tribunal",
        "communication",
        "core",
        "trust_balancer",
        "prompt",
        "request",
        "provider",
        "model",
        "delivery",
        "archive",
    ]
    result: list[StageDispositionSnapshot] = []
    for stage in pipeline_order:
        disp = dispositions.get(stage)
        if disp is not None:
            result.append(StageDispositionSnapshot(stage=stage, disposition=disp))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class PersonaModulationSnapshot:
    """Immutable snapshot of effective persona state modulation for fingerprinting."""

    cartridge_id: str = ""
    cartridge_version: str = ""
    selected_state_id: str = ""
    has_modulation: bool = False
    voice_texture: tuple[str, ...] = ()
    signature_phrasing: tuple[str, ...] = ()
    preferred_moves: tuple[str, ...] = ()
    forbidden_moves: tuple[str, ...] = ()
    lexical_bias: tuple[str, ...] = ()
    metaphor_bias: tuple[str, ...] = ()
    humor_boundary: str | None = None
    warmth_boundary: str | None = None


def _build_persona_modulation_snapshot(
    val: Any,
    trace: FullTurnTrace | None = None,
) -> PersonaModulationSnapshot | None:
    if val is None and trace is not None and getattr(trace, "persona_modulation", None) is not None:
        val = trace.persona_modulation

    if val is None:
        return None

    if isinstance(val, PersonaModulationSnapshot):
        return val

    if hasattr(val, "cartridge_id") and hasattr(val, "selected_state_id") and hasattr(val, "normalized_modulation"):
        norm = val.normalized_modulation or {}
        return PersonaModulationSnapshot(
            cartridge_id=val.cartridge_id,
            cartridge_version=val.cartridge_version,
            selected_state_id=val.selected_state_id,
            has_modulation=val.has_modulation,
            voice_texture=tuple(norm.get("voice_texture", ())),
            signature_phrasing=tuple(norm.get("signature_phrasing", ())),
            preferred_moves=tuple(norm.get("preferred_moves", ())),
            forbidden_moves=tuple(norm.get("forbidden_moves", ())),
            lexical_bias=tuple(norm.get("lexical_bias", ())),
            metaphor_bias=tuple(norm.get("metaphor_bias", ())),
            humor_boundary=norm.get("humor_boundary"),
            warmth_boundary=norm.get("warmth_boundary"),
        )

    if hasattr(val, "voice_texture") and hasattr(val, "preferred_moves"):
        return PersonaModulationSnapshot(
            has_modulation=True,
            voice_texture=tuple(val.voice_texture),
            signature_phrasing=tuple(val.signature_phrasing),
            preferred_moves=tuple(val.preferred_moves),
            forbidden_moves=tuple(val.forbidden_moves),
            lexical_bias=tuple(val.lexical_bias),
            metaphor_bias=tuple(val.metaphor_bias),
            humor_boundary=val.humor_boundary,
            warmth_boundary=val.warmth_boundary,
        )

    return None


@dataclass(frozen=True, slots=True)
class CognitiveSnapshot:
    """Complete typed snapshot of the cognitive front half result.

    Every field is semantic. No incidental UUIDs, timestamps, or object
    identities appear here. This type is the determinism contract.
    """

    snapshot_version: int = COGNITIVE_SNAPSHOT_VERSION

    observation: ObservationSnapshot | None = None
    hound_results: tuple[HoundResultSnapshot, ...] = ()
    signals: tuple[SignalSnapshot, ...] = ()
    pressures: tuple[PressureSnapshot, ...] = ()
    whisperer_field: WhispererFieldSnapshot | None = None
    pressure_verdict: TribunalVerdictSnapshot | None = None
    authority_verdict: TribunalVerdictSnapshot | None = None
    merged_verdict: TribunalVerdictSnapshot | None = None
    transition: TransitionSnapshot | None = None
    lord_findings: LordFindingsSnapshot | None = None
    persona_modulation: PersonaModulationSnapshot | None = None
    stage_dispositions: tuple[StageDispositionSnapshot, ...] = ()


def build_cognitive_snapshot(
    *,
    user_text: str,
    hound_results: list[HoundResult],
    signal_batch: SignalBatch,
    pressure_stack: PressureStack,
    whisperer_field: WhispererField,
    pressure_verdict: TribunalVerdict | None,
    authority_verdict: TribunalVerdict | None,
    merged_verdict: TribunalVerdict | None,
    transition: TransitionDecision | None,
    lord_findings: LordFindings | None = None,
    persona_modulation: Any = None,
    trace: FullTurnTrace,
    hound_bitfield_value: int = 0,
) -> CognitiveSnapshot:
    """Build a typed CognitiveSnapshot from live cognitive pipeline results.

    All incidental fields (UUIDs, timestamps, object identities) are
    stripped. The result is suitable for replay comparison and fingerprinting.
    """
    return CognitiveSnapshot(
        observation=ObservationSnapshot(
            hound_bitfield_value=hound_bitfield_value,
            user_text=user_text,
        ),
        hound_results=tuple(_build_hound_snapshot(r) for r in (hound_results or [])),
        signals=tuple(_build_signal_snapshot(s) for s in (signal_batch.signals if signal_batch else [])),
        pressures=tuple(
            _build_pressure_snapshot(p) for p in (pressure_stack.packets if pressure_stack else [])
        ),
        whisperer_field=_build_whisperer_snapshot(whisperer_field) if whisperer_field else None,
        pressure_verdict=_build_verdict_snapshot(pressure_verdict),
        authority_verdict=_build_verdict_snapshot(authority_verdict),
        merged_verdict=_build_verdict_snapshot(merged_verdict),
        transition=_build_transition_snapshot(transition) if transition else None,
        lord_findings=_build_lord_findings_snapshot(lord_findings) if lord_findings else None,
        persona_modulation=_build_persona_modulation_snapshot(persona_modulation, trace),
        stage_dispositions=_collect_stage_dispositions(trace),
    )


def cognitive_snapshot_fingerprint(snapshot: CognitiveSnapshot) -> str:
    """Compute a deterministic SHA-256 fingerprint of a CognitiveSnapshot.

    The fingerprint uses canonical JSON serialization with:
      - Stable field ordering (from dataclass field order)
      - Quantized floats (FINGERPRINT_FLOAT_DECIMALS)
      - No incidental values (timestamps, UUIDs are already excluded)
      - Version markers included
    """
    raw = asdict(snapshot)

    def _canonical(obj: Any) -> Any:
        if isinstance(obj, float):
            return round(obj, FINGERPRINT_FLOAT_DECIMALS)
        if isinstance(obj, dict):
            return {k: _canonical(v) for k, v in sorted(obj.items())}
        if isinstance(obj, (list, tuple)):
            return [_canonical(item) for item in obj]
        return obj

    canonical = _canonical(raw)
    serialized = json.dumps(canonical, sort_keys=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
