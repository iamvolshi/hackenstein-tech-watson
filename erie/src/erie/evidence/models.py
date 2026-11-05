"""Evidence domain models.

Immutable, frozen dataclasses for the canonical evidence domain. These are the
shapes the evidence engine moves; they carry no vendor types and no
persistence concerns.

Identity strategy (deterministic, ERIE-authoritative; no UUIDs, no timestamps,
no Firestore ids):
  - source_id       = "source_"      + sha256(type + location)[:16]
    (stable-id pattern; INGESTION_EXTRACTION_MAP.md:57, SHERLOCK stableId)
  - artifact_id     = "artifact_"    + sha256(source_id + content_fingerprint)[:16]
    (INGESTION_EXTRACTION_MAP.md:57: deterministic from content checksum + source)
  - canonical_id    = "canonical_"   + sha256(normalized_content)[:16]
    (deduplicated by content; INGESTION_ARCHITECTURE.md:80 CANONICAL stage)
  - EvidenceHash    = full sha256 content digest + byte size
    (INGESTION_AUDIT.md:48; INGESTION_EXTRACTION_MAP.md:21 `{ hash, size, ... }`)
  - EvidenceFingerprint = sha256 content digest truncated to 16 hex chars
    (SHERLOCK artifactIdentity.js computeContentChecksum:5-13)

``Evidence``, ``EvidenceReference``, ``EvidenceSet`` and ``EvidenceStore`` are
defined as engine contracts in ``erie.api.evidence`` and are re-exported from
this package's ``__init__``; they are not redefined here (no duplication of
knowledge/api-layer types).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from erie.evidence.provenance import EvidenceProvenance


class EvidenceClass(StrEnum):
    """Evidence class (SHERLOCK evidenceWeighting.js EVIDENCE_CLASSES)."""

    PRIMARY = "primary"
    SECONDARY = "secondary"
    SYSTEM = "system"


class EvidenceSufficiency(StrEnum):
    """Evidence sufficiency (SHERLOCK provenanceModel.js evidenceSufficiency)."""

    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"
    UNKNOWN = "unknown"


class IntegrityStatus(StrEnum):
    """Outcome of hash verification of an artifact's content."""

    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    MISMATCHED = "mismatched"
    MISSING = "missing"


@dataclass(frozen=True)
class EvidenceHash:
    """Full cryptographic digest of evidence content (integrity anchor).

    ``value`` is the full hex digest; ``size`` is the content byte length so
    size-only changes are still detectable. Preserves SHERLOCK's
    ``computeContentChecksum`` full-digest semantics used for hash verification
    (INGESTION_AUDIT.md:48; artifactReader.js hash-verified read).
    """

    algorithm: str = "sha256"
    value: str = ""
    size: int = 0

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class EvidenceFingerprint:
    """Short, content-addressed fingerprint used for identity and dedup.

    ``value`` is the truncated sha256 hex (16 chars), matching SHERLOCK's
    ``computeContentChecksum`` (artifactIdentity.js:5-13) which feeds
    ``artifactId``. ``size`` mirrors ``EvidenceHash`` for parallel validation.
    """

    algorithm: str = "sha256"
    value: str = ""
    size: int = 0

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class EvidenceSource:
    """A deterministic source ERIE reasons about.

    ``source_id`` is derived from the source's canonical descriptor
    (type + location) — never a UUID, Firestore id, or timestamp.
    """

    source_id: str
    type: str
    location: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Artifact:
    """A raw extracted artifact with integrity anchors.

    The artifact's ``artifact_id`` is deterministic (content fingerprint +
    source); ``hash`` and ``fingerprint`` are computed from ``content`` at
    creation and must verify against recomputation. ``provenance`` is attached
    separately via the lifecycle (never mutates the artifact in place).
    """

    artifact_id: str
    source_id: str
    content: str
    hash: EvidenceHash
    fingerprint: EvidenceFingerprint
    evidence_class: EvidenceClass = EvidenceClass.SECONDARY
    metadata: dict[str, Any] = field(default_factory=dict)
    acquired_at: datetime | None = None
    provenance: EvidenceProvenance | None = None

    def __str__(self) -> str:
        return self.artifact_id


@dataclass(frozen=True)
class CanonicalArtifact:
    """A canonical, deduplicated, hash-verified artifact.

    ``canonical_id`` is derived from *normalized* content so that the same
    work product canonicalizes to one id regardless of source (``CANONICAL``
    stage, INGESTION_ARCHITECTURE.md:80-93). ``exact_duplicate_of`` and
    ``revision_group_id`` carry the dedup/revision lineage observed by the
    inventory model (artifactInventoryModel.js:193-198).
    """

    canonical_id: str
    artifact_id: str
    hash: EvidenceHash
    size: int
    evidence_class: EvidenceClass = EvidenceClass.SECONDARY
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: EvidenceProvenance | None = None

    def __str__(self) -> str:
        return self.canonical_id
