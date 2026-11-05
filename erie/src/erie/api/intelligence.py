"""Intelligence contracts.

Reasoning operates strictly on evidence. It transforms evidence into claims;
it never creates new evidence. Generation, where it exists, is grounded in the
evidence set and cites it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from erie.api.evidence import EvidenceSet


@dataclass(frozen=True)
class InferenceRequest:
    """A request to reason over a given evidence set."""

    prompt: str
    evidence: EvidenceSet


@dataclass(frozen=True)
class InferenceResult:
    """The outcome of a reasoning pass.

    ``output`` is the produced artifact. ``evidence`` is the set the result is
    grounded in. ``claims`` are the supported claims derived from that
    evidence; every claim must reference the evidence that supports it.
    """

    output: str
    evidence: EvidenceSet
    claims: tuple[str, ...] = field(default_factory=tuple)


class ReasoningEngine(ABC):
    """Contract for reasoning over evidence.

    Implementations reason only over the supplied evidence set and never
    introduce facts absent from it.
    """

    @abstractmethod
    def infer(self, request: InferenceRequest) -> InferenceResult:
        """Reason over an evidence set and produce a grounded result."""
