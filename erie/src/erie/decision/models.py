"""Decision-domain models.

The Decision Domain answers one question:

  "Why did the engine choose this outcome instead of another?"

A Decision is the canonical, immutable record of an engine choice: what was
decided, why, what evidence supported it, what alternatives were considered,
what policy justified it, and how confident the engine was.

Decision records choices — it never makes them. It never performs reasoning or
execution. Decision references the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, assessment, strategy,
workflow, execution, planning, policy) but owns no copies — only references.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class DecisionType(StrEnum):
    """Kind of engine choice a decision records."""

    SELECT_STRATEGY = "select_strategy"
    SELECT_CANDIDATE = "select_candidate"
    APPROVE_PLAN = "approve_plan"
    REJECT_PLAN = "reject_plan"
    ATTACH_EXECUTION = "attach_execution"
    ADVANCE_PHASE = "advance_phase"
    COMPLETE_STEP = "complete_step"
    FAIL_STEP = "fail_step"
    SKIP_STEP = "skip_step"
    ACCEPT_EVIDENCE = "accept_evidence"
    RESOLVE_CLAIM = "resolve_claim"
    MERGE_ENTITY = "merge_entity"
    VERIFY_RELATIONSHIP = "verify_relationship"
    ACCEPT_CANON_EVENT = "accept_canon_event"


class DecisionEvidenceSource(StrEnum):
    """Engine domain a decision's supporting evidence references."""

    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    CANON = "canon"
    INVESTIGATION = "investigation"
    REASONING = "reasoning"
    ASSESSMENT = "assessment"
    STRATEGY = "strategy"


@dataclass(frozen=True)
class DecisionChoice:
    """The selected outcome of a decision.

    ``selected_reference`` is an engine reference (id) to the selected object.
    The choice is immutable.
    """

    choice_id: str
    decision_type: DecisionType
    selected_reference: str
    rationale: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.choice_id or not str(self.choice_id).strip():
            raise ValueError("DecisionChoice.choice_id is required.")
        if not isinstance(self.decision_type, DecisionType):
            raise ValueError(f"DecisionChoice.decision_type is invalid: {self.decision_type!r}.")
        if not self.selected_reference or not str(self.selected_reference).strip():
            raise ValueError("DecisionChoice.selected_reference is required.")
        if not self.rationale or not str(self.rationale).strip():
            raise ValueError("DecisionChoice.rationale is required.")


@dataclass(frozen=True)
class DecisionAlternative:
    """An option that was evaluated but not selected.

    Alternatives are observations — they are not failures.
    """

    alternative_id: str
    reference: str
    reason_not_selected: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.alternative_id or not str(self.alternative_id).strip():
            raise ValueError("DecisionAlternative.alternative_id is required.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("DecisionAlternative.reference is required.")
        if not self.reason_not_selected or not str(self.reason_not_selected).strip():
            raise ValueError("DecisionAlternative.reason_not_selected is required.")


@dataclass(frozen=True)
class DecisionEvidence:
    """A supporting engine reference for a decision.

    Decision owns no copies — only references (ids).
    """

    evidence_id: str
    reference: str
    source: DecisionEvidenceSource
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.evidence_id or not str(self.evidence_id).strip():
            raise ValueError("DecisionEvidence.evidence_id is required.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("DecisionEvidence.reference is required.")
        if not isinstance(self.source, DecisionEvidenceSource):
            raise ValueError(
                f"DecisionEvidence.source is invalid: {self.source!r}."
            )


@dataclass(frozen=True)
class DecisionJustification:
    """Deterministic justification for a decision.

    References the supporting policy, reasoning, assessment, and strategy
    results. Every decision must remain explainable.
    """

    justification_id: str
    supporting_policy: tuple[str, ...] = ()
    supporting_reasoning: tuple[str, ...] = ()
    supporting_assessment: tuple[str, ...] = ()
    supporting_strategy: tuple[str, ...] = ()
    explanation: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.justification_id or not str(self.justification_id).strip():
            raise ValueError("DecisionJustification.justification_id is required.")


@dataclass(frozen=True)
class DecisionConfidence:
    """Confidence in the decision itself.

    Separate from claim confidence, reasoning confidence, and assessment
    confidence. Deterministic and immutable.
    """

    level: float
    method: str
    factors: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.level < 0.0 or self.level > 1.0:
            raise ValueError(
                f"DecisionConfidence.level must be in [0, 1], got {self.level}."
            )
        if not self.method or not str(self.method).strip():
            raise ValueError("DecisionConfidence.method is required.")


@dataclass(frozen=True)
class DecisionSummary:
    """Immutable, derived summary of a decision.

    Contains only derived decision information.
    """

    decision_id: str = ""
    decision_type: DecisionType | None = None
    confidence: float = 0.0
    selected_reference: str = ""
    alternative_count: int = 0
    evidence_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.decision_type is not None and not isinstance(self.decision_type, DecisionType):
            raise ValueError(
                f"DecisionSummary.decision_type is invalid: {self.decision_type!r}."
            )
        if self.confidence < 0.0 or self.confidence > 1.0:
            raise ValueError(
                f"DecisionSummary.confidence must be in [0, 1], got {self.confidence}."
            )
        for name in ("alternative_count", "evidence_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"DecisionSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class DecisionIdentity:
    """The deterministic identity bundle for a decision.

    ``decision_id`` is derived from the decision type + selected reference +
    schema version. Never a UUID, timestamp, runtime state, or storage id.
    """

    decision_id: str
    decision_type: DecisionType
    selected_reference: str
    schema_version: int = 1


@dataclass(frozen=True)
class Decision:
    """A complete, immutable record of an engine choice.

    Records the selected choice, alternatives considered, supporting evidence,
    justification, and confidence. Decision records choices — it never makes
    them and never performs work.
    """

    decision_id: str
    decision_type: DecisionType
    choice: DecisionChoice
    alternatives: tuple[DecisionAlternative, ...] = ()
    evidence: tuple[DecisionEvidence, ...] = ()
    justification: DecisionJustification | None = None
    confidence: DecisionConfidence | None = None
    summary: DecisionSummary = field(default_factory=DecisionSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.decision_id


__all__ = [
    "Decision",
    "DecisionAlternative",
    "DecisionChoice",
    "DecisionConfidence",
    "DecisionEvidence",
    "DecisionEvidenceSource",
    "DecisionIdentity",
    "DecisionJustification",
    "DecisionSummary",
    "DecisionType",
]
