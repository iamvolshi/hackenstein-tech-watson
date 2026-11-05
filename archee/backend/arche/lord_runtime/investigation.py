"""Lord investigation contracts and engine.

Lords are persistent cognitive investigators. Each Lord owns a domain of
inquiry (threat, perception, recall, reason, social, reward) and maintains
investigations across turns by matching incoming hound evidence against
open investigations.

This module defines:
  - InvestigationEvidence: one piece of hound-derived evidence
  - LordInvestigation: an immutable investigation record
  - InvestigationStore: session-owned typed store
  - run_lords: the pipeline entry point that processes evidence and surfaces findings

Authority rule: Lords produce non-binding findings for Core. They do NOT
enter the Tribunal authority path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from .packet_contract import LordPacket

LORD_INVESTIGATION_VERSION: int = 1
"""Version of the investigation lifecycle and matching semantics."""


# ── Lifecycle constants ────────────────────────────────────────────────────

NOT_INVESTIGATED = "not_investigated"
OBSERVING = "observing"
SUSPICIOUS = "suspicious"
INVESTIGATING = "investigating"
CONCLUDING = "concluding"
CONVINCED = "convinced"
DISMISSED = "dismissed"

LIFECYCLE_STAGES = (
    NOT_INVESTIGATED,
    OBSERVING,
    SUSPICIOUS,
    INVESTIGATING,
    CONCLUDING,
    CONVINCED,
    DISMISSED,
)

INVESTIGATION_OPEN = "open"
INVESTIGATION_CLOSED = "closed"

# ── Lord identity map ──────────────────────────────────────────────────────

LORD_DOMAIN_MAP: dict[str, int] = {
    "threat": 0,
    "perception": 1,
    "recall": 2,
    "reason": 3,
    "social": 4,
    "reward": 5,
}

LORD_QUESTIONS: dict[str, str] = {
    "threat": "Is this dangerous?",
    "perception": "What changed?",
    "recall": "Have I seen this before?",
    "reason": "Does this make sense?",
    "social": "What is the likely social meaning?",
    "reward": "What outcome is beneficial?",
}

LORD_HOUND_FAMILIES: dict[str, str] = {
    "threat": "threat",
    "perception": "perception",
    "reason": "reason",
    "recall": "recall",
    "social": "social",
    "reward": "reward",
}


# ── Evidence ───────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class InvestigationEvidence:
    """One piece of hound-derived evidence for a Lord investigation."""

    evidence_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str = ""
    turn_id: str = ""
    hound_name: str = ""
    hound_domain: str = ""
    detected: bool = False
    signal_type: str = ""
    signal_domain: str = ""
    weight: float = 0.0
    confidence: float = 0.0
    evidence_key: str = ""


# ── Investigation ──────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class LordInvestigation:
    """Immutable record of a Lord's investigation into one subject."""

    investigation_id: str = field(default_factory=lambda: str(uuid4()))
    lord_id: str = ""
    subject: str = ""
    question: str = ""
    status: str = INVESTIGATION_OPEN
    lifecycle_stage: str = NOT_INVESTIGATED
    confidence: float = 0.0
    weight: float = 0.0
    supporting_count: int = 0
    challenging_count: int = 0
    total_evidence: int = 0
    positive_evidence: int = 0
    last_updated_turn: int = 0
    created_turn: int = 0
    version: int = 1
    finding: str | None = None


# ── Findings (output to Core) ──────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class LordFinding:
    """A single Lord's finding for Core assembly.

    Lords that have not reached a conclusion produce no finding.
    """

    lord_id: str
    subject: str
    question: str
    lifecycle_stage: str
    confidence: float
    weight: float
    supporting_count: int
    challenging_count: int
    total_evidence: int
    finding: str | None = None


@dataclass(frozen=True, slots=True)
class LordFindings:
    """All Lord findings for one turn, delivered to Core."""

    version: int = LORD_INVESTIGATION_VERSION
    findings: tuple[LordFinding, ...] = ()
    investigation_count: int = 0
    active_investigation_count: int = 0
    concluded_count: int = 0


# ── Investigation Store ────────────────────────────────────────────────────

class InvestigationStore:
    """Session-owned store for Lord investigations.

    This store is designed for turn-by-turn persistence. In a stateless
    single-turn context, create a fresh store per call. In a session context,
    pass the same store across turns.
    """

    def __init__(self) -> None:
        self._investigations: dict[str, LordInvestigation] = {}
        self._turn_number: int = 0

    @property
    def turn_number(self) -> int:
        return self._turn_number

    @turn_number.setter
    def turn_number(self, value: int) -> None:
        self._turn_number = value

    def get_all(self) -> tuple[LordInvestigation, ...]:
        return tuple(self._investigations.values())

    def get_open(self) -> tuple[LordInvestigation, ...]:
        return tuple(
            inv for inv in self._investigations.values()
            if inv.status == INVESTIGATION_OPEN
        )

    def get_by_lord(self, lord_id: str) -> tuple[LordInvestigation, ...]:
        return tuple(
            inv for inv in self._investigations.values()
            if inv.lord_id == lord_id
        )

    def find_matching(
        self, lord_id: str, subject: str,
    ) -> LordInvestigation | None:
        for inv in self._investigations.values():
            if inv.lord_id == lord_id and inv.subject == subject and inv.status == INVESTIGATION_OPEN:
                return inv
        return None

    def get_by_id(self, investigation_id: str) -> LordInvestigation | None:
        return self._investigations.get(investigation_id)

    def save(self, investigation: LordInvestigation) -> None:
        self._investigations[investigation.investigation_id] = investigation

    def count(self) -> int:
        return len(self._investigations)


# ── Lifecycle advancement ──────────────────────────────────────────────────

def _advance_lifecycle(
    current: str,
    total_evidence: int,
    positive_count: int,
    supporting_count: int,
    challenging_count: int,
    weight: float,
    confidence: float,
) -> tuple[str, str | None]:
    """Determine the next lifecycle stage and optional finding text.

    Returns (new_stage, finding).
    """
    if total_evidence == 0:
        return NOT_INVESTIGATED, None

    if challenging_count > supporting_count and total_evidence >= 2:
        return DISMISSED, "Insufficient consistent evidence; investigation dismissed."

    reliable = positive_count >= 2 and confidence >= 0.5 and weight >= 0.3

    if total_evidence >= 8 and reliable and positive_count >= 6:
        return CONVINCED, "Overwhelming evidence supports a confident conclusion."

    if total_evidence >= 5 and reliable and positive_count >= 4:
        return CONCLUDING, "Sufficient evidence supports a conclusion."

    if total_evidence >= 4 and positive_count >= 3:
        return INVESTIGATING, "Multiple consistent evidence points warrant deeper investigation."

    if total_evidence >= 2 and positive_count >= 1:
        return SUSPICIOUS, "Repeated evidence raises suspicion."

    if total_evidence >= 1:
        return OBSERVING, "Initial evidence observed; monitoring."

    return current, None


def _build_evidence_key(hound_domain: str, hound_name: str) -> str:
    return f"{hound_domain}:{hound_name}"


def _hound_result_to_evidence(
    *,
    hound_name: str,
    hound_domain: str,
    detected: bool,
    packet_id: str,
    turn_id: str,
    signal_domain: str,
    weight: float = 0.4,
    confidence: float = 1.0,
) -> InvestigationEvidence:
    return InvestigationEvidence(
        packet_id=packet_id,
        turn_id=turn_id,
        hound_name=hound_name,
        hound_domain=hound_domain,
        detected=detected,
        signal_type=hound_name,
        signal_domain=signal_domain,
        weight=weight if detected else 0.0,
        confidence=confidence,
        evidence_key=_build_evidence_key(hound_domain, hound_name),
    )


# ── Pipeline entry point ───────────────────────────────────────────────────

def run_lords(
    hound_results: list[Any],
    *,
    packet_id: str = "",
    turn_id: str = "",
    store: InvestigationStore | None = None,
) -> LordFindings:
    """Process hound results through Lord investigations.

    Each hound result is converted to evidence. Evidence is matched against
    open investigations for the corresponding Lord domain. New investigations
    are created for unmatched evidence. Lifecycle stages are advanced based
    on accumulated evidence.

    Parameters
    ----------
    hound_results
        Ordered list of HoundResult objects from all six hound families.
    packet_id
        The active packet_id for evidence attribution.
    turn_id
        The active turn identifier.
    store
        Optional InvestigationStore for cross-turn persistence. When None,
        a fresh store is created (single-turn mode).

    Returns
    -------
    LordFindings
        Structured findings for Core assembly.
    """
    if store is None:
        store = InvestigationStore()

    store.turn_number += 1

    # Group hound results by domain
    by_domain: dict[str, list[Any]] = {}
    for result in hound_results:
        domain = getattr(result, "domain", "unknown")
        by_domain.setdefault(domain, []).append(result)

    findings: list[LordFinding] = []

    for lord_domain in LORD_DOMAIN_MAP:
        results = by_domain.get(lord_domain, [])
        if not results:
            continue

        # Convert hound results to evidence
        evidence_list: list[InvestigationEvidence] = []
        for r in results:
            sig_domain = _hound_domain_to_signal_domain(r.domain)
            ev = _hound_result_to_evidence(
                hound_name=r.name,
                hound_domain=r.domain,
                detected=r.detected,
                packet_id=packet_id,
                turn_id=turn_id,
                signal_domain=sig_domain,
                weight=0.4 if r.detected else 0.0,
                confidence=1.0,
            )
            evidence_list.append(ev)

        # Match evidence to existing investigation or create new
        positive_detections = [e for e in evidence_list if e.detected]
        if not positive_detections:
            continue

        # Use the first positive detection's hound_name as the subject
        subject = positive_detections[0].hound_domain

        existing = store.find_matching(lord_domain, subject)
        if existing is not None:
            inv = existing
        else:
            inv = LordInvestigation(
                lord_id=lord_domain,
                subject=subject,
                question=LORD_QUESTIONS.get(lord_domain, ""),
                created_turn=store.turn_number,
                last_updated_turn=store.turn_number,
            )

        # Accumulate evidence
        total_evidence = inv.total_evidence + len(positive_detections)
        positive_count = inv.positive_evidence + len(positive_detections)
        supporting = inv.supporting_count + sum(1 for e in positive_detections if e.weight > 0)
        challenging = inv.challenging_count + sum(0 for e in evidence_list if not e.detected)
        accumulated_weight = inv.weight + sum(e.weight for e in positive_detections)
        avg_confidence = (
            (inv.confidence * inv.total_evidence + sum(e.confidence for e in positive_detections))
            / max(total_evidence, 1)
        )

        new_stage, finding_text = _advance_lifecycle(
            current=inv.lifecycle_stage,
            total_evidence=total_evidence,
            positive_count=positive_count,
            supporting_count=supporting,
            challenging_count=challenging,
            weight=accumulated_weight,
            confidence=avg_confidence,
        )

        new_status = INVESTIGATION_CLOSED if new_stage in (CONVINCED, CONCLUDING, DISMISSED) else INVESTIGATION_OPEN

        inv = LordInvestigation(
            investigation_id=inv.investigation_id,
            lord_id=inv.lord_id,
            subject=inv.subject,
            question=inv.question,
            status=new_status,
            lifecycle_stage=new_stage,
            confidence=round(avg_confidence, 4),
            weight=round(min(accumulated_weight, 10.0), 4),
            supporting_count=supporting,
            challenging_count=challenging,
            total_evidence=total_evidence,
            positive_evidence=positive_count,
            last_updated_turn=store.turn_number,
            created_turn=inv.created_turn,
            version=inv.version + 1,
            finding=finding_text,
        )
        store.save(inv)

        # Produce finding for Core if the investigation has reached a meaningful stage
        if new_stage in (SUSPICIOUS, INVESTIGATING, CONCLUDING, CONVINCED, DISMISSED):
            findings.append(LordFinding(
                lord_id=inv.lord_id,
                subject=inv.subject,
                question=inv.question,
                lifecycle_stage=new_stage,
                confidence=inv.confidence,
                weight=inv.weight,
                supporting_count=inv.supporting_count,
                challenging_count=inv.challenging_count,
                total_evidence=inv.total_evidence,
                finding=finding_text,
            ))

    open_invs = [inv for inv in store.get_open() if inv.lifecycle_stage != NOT_INVESTIGATED]

    return LordFindings(
        findings=tuple(findings),
        investigation_count=store.count(),
        active_investigation_count=len(open_invs),
        concluded_count=sum(1 for inv in store.get_all() if inv.status == INVESTIGATION_CLOSED),
    )


def _hound_domain_to_signal_domain(domain: str) -> str:
    mapping = {
        "threat": "text",
        "perception": "text",
        "reason": "text",
        "recall": "memory",
        "social": "text",
        "reward": "text",
    }
    return mapping.get(domain, "unknown")
