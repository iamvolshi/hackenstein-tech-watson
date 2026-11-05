"""Evidence engine contracts (ports).

Abstract interfaces only — no implementations, no storage, no adapters
(OCME-009 §Contracts). Concrete adapters implement these for Firestore,
Storage, etc., behind the boundary.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.evidence.models import (
    Artifact,
    CanonicalArtifact,
    EvidenceSource,
)

__all__ = [
    "EvidenceIdentityProvider",
    "EvidenceValidator",
    "ArtifactRepository",
    "SourceRepository",
    "EvidenceRepository",
]


class EvidenceIdentityProvider(ABC):
    """Deterministic, storage-agnostic identity generation."""

    @abstractmethod
    def source_id(self, source_type: str, location: str) -> str:
        """Deterministic source id from canonical descriptor."""

    @abstractmethod
    def artifact_id(self, source_id: str, fingerprint: str) -> str:
        """Deterministic artifact id from source lineage + content fingerprint."""

    @abstractmethod
    def canonical_id(self, hash_value: str, size: int) -> str:
        """Deterministic canonical id from content hash + size."""

    @abstractmethod
    def content_fingerprint(self, content: str | None) -> str:
        """Truncated content fingerprint (e.g. 16-hex sha256)."""

    @abstractmethod
    def content_hash(self, content: str | None) -> str:
        """Full content hash value for integrity verification."""


class EvidenceValidator(ABC):
    """Engine-invariant validation of evidence records."""

    @abstractmethod
    def validate_source(self, source: EvidenceSource) -> bool:
        """True iff the source's identity is internally consistent."""

    @abstractmethod
    def validate_artifact(self, artifact: Artifact) -> bool:
        """True iff the artifact's hash/fingerprint/identity verify."""

    @abstractmethod
    def validate_canonical(self, canonical: CanonicalArtifact) -> bool:
        """True iff a canonical artifact's id, hash, and lineage are consistent."""


class SourceRepository(ABC):
    """Port for durable source records (implementation is an adapter concern)."""

    @abstractmethod
    def get(self, source_id: str) -> EvidenceSource | None: ...

    @abstractmethod
    def add(self, source: EvidenceSource) -> EvidenceSource: ...

    @abstractmethod
    def find(self, query: str) -> tuple[EvidenceSource, ...]: ...


class ArtifactRepository(ABC):
    """Port for durable artifact records (implementation is an adapter concern)."""

    @abstractmethod
    def get(self, artifact_id: str) -> Artifact | None: ...

    @abstractmethod
    def add(self, artifact: Artifact) -> Artifact: ...

    @abstractmethod
    def find(self, query: str) -> tuple[Artifact, ...]: ...


class EvidenceRepository(ABC):
    """Port for indexing/querying evidence against sources and artifacts."""

    @abstractmethod
    def put(self, evidence: Evidence) -> None: ...

    @abstractmethod
    def get(self, reference: EvidenceReference) -> Evidence | None: ...

    @abstractmethod
    def find(self, query: str) -> EvidenceSet: ...

    @abstractmethod
    def by_source(self, source_id: str) -> tuple[Evidence, ...]: ...
