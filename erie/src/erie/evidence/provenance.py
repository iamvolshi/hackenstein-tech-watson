"""Evidence provenance.

Provenance is a first-class, immutable engine concept. It records where an
evidence item came from and every transform it endured, so every conclusion
stays explainable and traceable.

Captured lineage (per ERIE recommendation §3 / SHERLOCK provenanceModel.js):
  - origin               : the original source descriptor
  - acquisition_method   : how the evidence entered ERIE (free-form, validated non-empty)
  - parent relationships : parent_source_id / parent_artifact_id (lineage)
  - transformation_lineage: ordered ids of transforms applied (SHERLOCK transforms)
  - canonical_lineage    : ordered canonical ids this artifact descended from
  - chain of custody     : immutable, append-only list of custody events
  - integrity metadata   : IntegrityStatus + EvidenceHash at capture
  - sufficiency          : EvidenceSufficiency

Identity rule: provenance is *data*. It may carry an optional ``occurred_at``
on custody events (caller-supplied), but **no identity is ever derived from a
timestamp** — the engine never generates timestamps; it only accepts them as
provenance facts (see lifecycle.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from erie.evidence.models import (
    EvidenceHash,
    EvidenceSufficiency,
    IntegrityStatus,
)

__all__ = [
    "ChainEntry",
    "EvidenceProvenance",
]


@dataclass(frozen=True)
class ChainEntry:
    """A single, immutable chain-of-custody event.

    ``occurred_at`` is optional caller-supplied provenance data (not used for
    any identity derivation). ``stage``/``actor`` are required.
    """

    stage: str
    actor: str
    description: str = ""
    occurred_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvidenceProvenance:
    """Immutable provenance bound to an evidence record.

    Construction is append-only through the lifecycle: custody events are added
    via :func:`erie.evidence.lifecycle.append_custody_event`, which returns a new
    immutable provenance.
    """

    origin: str
    acquisition_method: str
    parent_source_id: str | None = None
    parent_artifact_id: str | None = None
    transformation_lineage: tuple[str, ...] = ()
    canonical_lineage: tuple[str, ...] = ()
    chain_of_custody: tuple[ChainEntry, ...] = ()
    integrity: IntegrityStatus = IntegrityStatus.UNVERIFIED
    hash: EvidenceHash | None = None
    sufficiency: EvidenceSufficiency = EvidenceSufficiency.UNKNOWN
    metadata: dict[str, Any] = field(default_factory=dict)
