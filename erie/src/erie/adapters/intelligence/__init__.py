"""Evidence-grounded reference reasoning adapter.

A first-party concrete implementation of
:class:`~erie.api.intelligence.ReasoningEngine` built on ERIE's evidence-first
architecture. It reasons exclusively over the ``EvidenceSet`` supplied in each
:class:`~erie.api.intelligence.InferenceRequest` and never introduces facts
absent from that set.

This is the application-facing inference surface: applications resolve the
``ReasoningEngine`` contract from the container and call ``infer``. The
deterministic investigation-evaluation domain (``erie.reasoning``) remains
untouched and independent; this adapter introduces no competing reasoning
path.
"""

from __future__ import annotations

from erie.api.evidence import EvidenceSet
from erie.api.intelligence import (
    InferenceRequest,
    InferenceResult,
    ReasoningEngine,
)
from erie.core.registry import ComponentRegistry

__all__ = [
    "EvidenceGroundedReasoningEngine",
    "register_reasoning_engine",
]


class EvidenceGroundedReasoningEngine(ReasoningEngine):
    """A concrete :class:`ReasoningEngine` grounded in the supplied evidence.

    ``infer`` reasons strictly over ``request.evidence``. It derives
    deterministic claims directly from that evidence, produces a grounded
    artifact, and returns the same evidence set in the result so every claim
    remains traceable. No facts are introduced beyond the evidence and no model
    provider is required.
    """

    def infer(self, request: InferenceRequest) -> InferenceResult:
        grounded = _grounded_evidence(request)
        claims = _derive_claims(grounded)
        output = _grounded_output(request.prompt, grounded)
        return InferenceResult(
            output=output,
            evidence=request.evidence,
            claims=claims,
        )


def _grounded_evidence(request: InferenceRequest) -> EvidenceSet:
    """The subset of evidence relevant to the prompt, deterministically.

    Relevance is a case-insensitive substring match of the prompt over evidence
    content, mirroring the ``EvidenceStore.find`` semantics. An empty prompt
    matches every record.
    """
    prompt = str(request.prompt).casefold()
    return EvidenceSet(
        items=tuple(
            evidence
            for evidence in request.evidence
            if not prompt or prompt in evidence.content.casefold()
        )
    )


def _derive_claims(grounded: EvidenceSet) -> tuple[str, ...]:
    """Deterministic, evidence-derived claim statements.

    Each claim carries the reference to the evidence that supports it, so
    every claim remains traceable to its source. Claims are derived strictly
    from evidence; no new facts are created.
    """
    return tuple(
        f"{evidence.reference.source_id}/{evidence.reference.location}: "
        f"{evidence.content}"
        for evidence in grounded
    )


def _grounded_output(prompt: str, grounded: EvidenceSet) -> str:
    """A deterministic grounded artifact citing the evidence it uses.

    The artifact names the evidence references the inference is grounded in.
    It never states anything the evidence does not support.
    """
    if not grounded.items:
        return "No grounded conclusion: the request evidence does not support the prompt."
    references = ", ".join(
        f"{evidence.reference.source_id}/{evidence.reference.location}"
        for evidence in grounded
    )
    return f"Grounded in evidence from: {references}."


def register_reasoning_engine(container: ComponentRegistry) -> None:
    """Bind the reference evidence-grounded :class:`ReasoningEngine`.

    Resolve :class:`ReasoningEngine` from ``container`` after registration to
    obtain a working implementation that reasons strictly over the evidence
    set supplied in each :class:`InferenceRequest`.
    """
    container.register(ReasoningEngine, EvidenceGroundedReasoningEngine())
