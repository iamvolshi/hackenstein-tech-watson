"""Retrieval execution context.

Mutable state threaded through the retrieval pipeline. Stages read and write
the context; the context contains no engine state and no vendor types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from erie.api.evidence import EvidenceReference, EvidenceSet
from erie.api.retrieval import RetrievalRequest


@dataclass(frozen=True)
class RawCandidate:
    """An opaque candidate produced by a source.

    ``data`` is provider-specific and must never leak past a normalizer. The
    normalizer converts raw candidates into canonical ``Evidence``.
    """

    source_id: str
    data: object


@dataclass(frozen=True)
class RetrievalPlan:
    """A selected retrieval strategy.

    ``strategy`` names the approach (for example ``semantic``, ``keyword``,
    ``hybrid``, ``graph``). ``options`` carry strategy-specific settings.
    """

    strategy: str
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalContext:
    """Mutable execution state shared between retrieval stages.

    ``evidence`` is the current best evidence set: normalization, ranking, and
    filtering each replace it as the pipeline progresses. ``scores`` records
    per-evidence scores produced during ranking.
    """

    request: RetrievalRequest
    plan: RetrievalPlan | None = None
    sources: tuple[str, ...] = ()
    candidates: list[RawCandidate] = field(default_factory=list)
    evidence: EvidenceSet = EvidenceSet()
    scores: dict[EvidenceReference, float] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    diagnostics: dict[str, Any] = field(default_factory=dict)
