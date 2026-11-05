"""Build seed structures from Myth output."""

from __future__ import annotations

from .meaning import MythRecord
from .seeds import AsyncSeed, SeedEvidence, SeedEvent, SeedTrace


def build_seed_from_myth(myth: MythRecord) -> AsyncSeed:
    """Build a dormant cognitive seed from a Myth record."""
    weight = float(myth.metadata.get("strength", myth.confidence))
    evidence = SeedEvidence(
        source="myth_record",
        weight_delta=weight,
        confidence_delta=myth.confidence,
        summary=myth.statement,
        metadata={"myth_id": myth.myth_id, "evidence_ids": list(myth.evidence_ids), **myth.metadata},
    )
    seed = AsyncSeed(
        seed_type="myth",
        label=myth.metadata.get("theme"),
        weight=weight,
        confidence=myth.confidence,
        status="dormant",
        evidence=[evidence],
        metadata={"source": "myth_record", "myth_id": myth.myth_id, **myth.metadata},
    )
    evidence.seed_id = seed.seed_id
    return seed


def build_seed_trace_from_myths(myths: list[MythRecord]) -> SeedTrace:
    """Build a seed trace from Myth records."""
    seeds = [build_seed_from_myth(myth) for myth in myths]
    events = [
        SeedEvent(
            event_type="SEED_CREATE",
            seed_id=seed.seed_id,
            evidence=seed.evidence[0] if seed.evidence else None,
            metadata={"source": "myth_record", **seed.metadata},
        )
        for seed in seeds
    ]
    return SeedTrace(
        seeds=seeds,
        events=events,
        notes=["myth_to_seed_handoff"],
        metadata={"source": "myth_records", "count": len(seeds)},
    )
