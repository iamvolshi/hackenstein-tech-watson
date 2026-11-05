"""Passive external epistemic grounding boundary protocol (ERIE boundary).

Architectural law: ERIE externalizes knowing; ELLE externalizes learning.
ELLE retains developmental learning judgment without prescribing ERIE internals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from elle._internal import (
    _freeze,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
    _require_unit_interval,
    _sequence,
)


class EpistemicGroundingStatus(str, Enum):
    """Resolution status of external epistemic grounding inquiries."""

    VERIFIED = "verified"
    REFUTED = "refuted"
    CONTRADICTORY = "contradictory"
    INDETERMINATE = "indeterminate"
    PENDING = "pending"


@dataclass(frozen=True)
class EpistemicInquiry:
    """Inquiry submitted to an external epistemic grounding authority (ERIE)."""

    inquiry_id: str
    query: str
    context_markers: Sequence[str] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.inquiry_id, "inquiry_id and query must be non-empty")
        _require_non_blank_str(self.query, "inquiry_id and query must be non-empty")
        object.__setattr__(
            self, "context_markers", _sequence(self.context_markers, "context_markers")
        )
        if any(not isinstance(marker, str) for marker in self.context_markers):
            raise TypeError("context_markers must contain strings")
        if any(not isinstance(marker, str) or not marker for marker in self.context_markers):
            raise ValueError("context_markers must contain non-empty strings")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))


@dataclass(frozen=True)
class EpistemicEvidence:
    """External grounding evidence returned by an epistemic authority."""

    evidence_id: str
    inquiry_id: str
    status: EpistemicGroundingStatus
    confidence: float | None = None
    claims: Sequence[str] = field(default_factory=tuple)
    provenance_markers: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.evidence_id, "evidence_id and inquiry_id must be non-empty")
        _require_non_empty_str(self.inquiry_id, "evidence_id and inquiry_id must be non-empty")
        object.__setattr__(self, "claims", _sequence(self.claims, "claims"))
        if any(not isinstance(claim, str) for claim in self.claims):
            raise TypeError("claims must contain strings")
        if not isinstance(self.status, EpistemicGroundingStatus):
            try:
                object.__setattr__(self, "status", EpistemicGroundingStatus(self.status))
            except ValueError as exc:
                raise ValueError(f"unsupported epistemic status: {self.status!r}") from exc
        if self.confidence is not None:
            _require_unit_interval(
                self.confidence, "confidence must be between 0.0 and 1.0 or None"
            )
        _require_mapping(self.provenance_markers, "provenance_markers must be a mapping")
        object.__setattr__(self, "provenance_markers", _freeze(self.provenance_markers))


@runtime_checkable
class EpistemicGroundingProvider(Protocol):
    """Protocol modeling passive external epistemic grounding without binding concrete ERIE schemas."""

    async def query_grounding(self, inquiry: EpistemicInquiry) -> EpistemicEvidence:
        """Request epistemic grounding for an inquiry."""
        ...

    def is_available(self) -> bool:
        """Check if the epistemic grounding provider is reachable."""
        ...
