"""Build Core structures from Tribunal verdicts."""

from __future__ import annotations

from .core import CoreAssembly, CoreContext, ResponseSeed
from .governance import TribunalVerdict
from .whisperers import WhispererField


def build_core_context_from_tribunal(
    *,
    verdict: TribunalVerdict,
    whisperers: WhispererField | None = None,
    memory_context: dict | None = None,
    metadata: dict | None = None,
) -> CoreContext:
    """Build the Core context from a Tribunal verdict.

    Core receives authority; it does not decide authority.
    """
    return CoreContext(
        packet_id=verdict.packet_id,
        tribunal_verdict=verdict,
        whisperer_field=whisperers,
        memory_context=memory_context or {},
        metadata={**(metadata or {}), "source": "tribunal_verdict"},
    )


def build_response_seed_from_core_context(context: CoreContext) -> ResponseSeed:
    """Build a structural response seed from Core context."""
    verdict = context.tribunal_verdict
    authority_context = verdict.authority.as_dict() if verdict else {}
    return ResponseSeed(
        packet_id=context.packet_id,
        purpose="authorized_response_seed",
        authority_context=authority_context,
        evidence_context={
            "tribunal_verdict": verdict.as_dict() if verdict else None,
            "whisperers": context.whisperer_field.as_dict() if context.whisperer_field else None,
            "memory": context.memory_context,
        },
        constraints={
            "admissible": verdict.admissible if verdict else None,
            "state_authorized": verdict.authority.state_authorized if verdict else False,
            "mode_authorized": verdict.authority.mode_authorized if verdict else False,
            "emergency_authorized": verdict.authority.emergency_authorized if verdict else False,
        },
        unresolved=[] if verdict and verdict.admissible else ["tribunal_admissibility_unresolved"],
        metadata={"source": "core_context"},
    )


def build_core_assembly_from_tribunal(
    *,
    verdict: TribunalVerdict,
    whisperers: WhispererField | None = None,
    memory_context: dict | None = None,
    metadata: dict | None = None,
) -> CoreAssembly:
    """Build CoreAssembly from a Tribunal verdict and optional context."""
    context = build_core_context_from_tribunal(
        verdict=verdict,
        whisperers=whisperers,
        memory_context=memory_context,
        metadata=metadata,
    )
    seed = build_response_seed_from_core_context(context)
    return CoreAssembly(
        packet_id=verdict.packet_id,
        context=context,
        response_seed=seed,
        metadata={**(metadata or {}), "source": "tribunal_verdict"},
    )
