"""Attributable Assessment domain model.

An Assessment is an attributable evaluation produced by applying an authorized
Procedure to applicable developmental material.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Mapping, Optional

from elle._internal import (
    _freeze,
    _now_utc,
    _require_datetime,
    _require_instance,
    _require_mapping,
    _require_non_empty_str,
    _require_unit_interval,
)


class AssessmentVerdict(str, Enum):
    """Standard verdict classes resulting from a procedure's evaluation."""

    SATISFIED = "satisfied"
    ATTENTION_REQUIRED = "attention_required"
    INCONCLUSIVE = "inconclusive"
    NOT_APPLICABLE = "not_applicable"
    NEUTRAL = "neutral"


@dataclass(frozen=True, slots=True)
class Assessment:
    """Attributable output produced by evaluating developmental material.

    Records the procedure, concern, verdict, rationale, and confidence score
    associated with an evaluation.
    """

    assessment_id: str
    concern_id: str
    procedure_id: str
    verdict: AssessmentVerdict | str
    rationale: str
    confidence: float
    timestamp: datetime = field(default_factory=_now_utc)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(
            self.assessment_id, "assessment_id, concern_id, and procedure_id must be non-empty"
        )
        _require_non_empty_str(
            self.concern_id, "assessment_id, concern_id, and procedure_id must be non-empty"
        )
        _require_non_empty_str(
            self.procedure_id, "assessment_id, concern_id, and procedure_id must be non-empty"
        )
        _require_datetime(self.timestamp, "timestamp must be a datetime")
        _require_instance(self.rationale, str, "rationale must be a string")
        _require_unit_interval(
            self.confidence,
            f"Assessment confidence must be between 0.0 and 1.0, got {self.confidence}",
        )
        if isinstance(self.verdict, str) and not isinstance(self.verdict, AssessmentVerdict):
            normalized: Optional[AssessmentVerdict] = None
            try:
                normalized = AssessmentVerdict(self.verdict)
            except ValueError:
                try:
                    # The enum's own vocabulary in any casing ("SATISFIED",
                    # "Satisfied") must resolve to the same member; otherwise
                    # the same verdict would classify differently depending
                    # on the case it was typed in.
                    normalized = AssessmentVerdict(self.verdict.strip().lower())
                except ValueError:
                    normalized = None
            if normalized is not None:
                object.__setattr__(self, "verdict", normalized)
            # Else: allow domain-specific string verdicts outside the enum.
        if not isinstance(self.verdict, (AssessmentVerdict, str)):
            raise TypeError("verdict must be an AssessmentVerdict or string")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @property
    def id(self) -> str:
        """Alias for assessment_id."""
        return self.assessment_id

    @classmethod
    def create(
        cls,
        concern_id: str,
        procedure_id: str,
        verdict: AssessmentVerdict | str,
        rationale: str,
        confidence: float = 1.0,
        metadata: Optional[Mapping[str, Any]] = None,
        assessment_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> Assessment:
        """Factory method to construct an immutable Assessment."""
        if assessment_id is not None:
            _require_non_empty_str(
                assessment_id, "assessment_id must be non-empty when provided"
            )
        return cls(
            assessment_id=assessment_id if assessment_id is not None else str(uuid.uuid4()),
            concern_id=concern_id,
            procedure_id=procedure_id,
            verdict=verdict,
            rationale=rationale,
            confidence=confidence,
            metadata=dict(metadata) if metadata is not None else {},
            timestamp=timestamp if timestamp is not None else _now_utc(),
        )
