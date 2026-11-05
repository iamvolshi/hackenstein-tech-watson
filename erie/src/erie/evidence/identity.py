"""Deterministic evidence identity.

ERIE-authoritative identity strategy — every id is a pure function of content
and lineage. No UUIDs, timestamps, runtime state, storage location, Firestore
ids, or upload order participate in any identity.

  source_id      = "source_"     + sha256(descriptor)[:16]
  fingerprint    = sha256(content)[:16]   (16-hex, SHERLOCK computeContentChecksum)
  hash           = full sha256(content) hex + byte size
  artifact_id    = "artifact_"   + sha256(source_id + "|" + fingerprint)[:16]
  canonical_id   = "canonical_"  + sha256(hash_value + ":" + size)[:16]

References: INGESTION_EXTRACTION_MAP.md:57-58 (artifactId from content checksum
+ source); INGESTION_AUDIT.md:48 (SHA-256 content fingerprint);
SHERLOCK artifactIdentity.js computeContentChecksum (5-13) and
generate*ArtifactId (15-34).
"""

from __future__ import annotations

import hashlib

from erie.evidence.models import (
    EvidenceFingerprint,
    EvidenceHash,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

IDENTITY_HASH_LENGTH = 16


def normalize_content(content: str) -> str:
    """Normalize content for canonical identity / deduplication.

    Lowercase, strip, and collapse internal whitespace to single spaces so
    cosmetic differences do not fork a canonical id. (Canonicalization,
    INGESTION_ARCHITECTURE.md CANONICAL stage.)
    """
    if not content:
        return ""
    return " ".join(str(content).lower().strip().split())


def is_source_stable(source_type: str, location: str) -> bool:
    """A source descriptor is deterministic when type and location are non-empty."""
    return bool(source_type and source_type.strip()) and bool(location and str(location).strip())


def source_id(source_type: str, location: str) -> str:
    """Deterministic source id from the canonical descriptor (type + location).

    Mirrors SHERLOCK ``stableId(prefix, source)`` (:3-6) but replaces the
    Firestore-sourced ``source.id`` with a content-derived digest, preserving
    the stable-prefix identity contract without depending on storage ids.
    """
    descriptor = f"{source_type}:{location}".lower().strip()
    return f"source_{_truncate(_sha256_hex(descriptor))}"


def content_hash(content: str | None) -> EvidenceHash:
    """Full SHA-256 content digest plus byte size (integrity anchor)."""
    if content is None:
        content = ""
    payload = content.encode("utf-8")
    return EvidenceHash(
        algorithm="sha256",
        value=hashlib.sha256(payload).hexdigest(),
        size=len(payload),
    )


def content_fingerprint(content: str | None) -> EvidenceFingerprint:
    """Truncated SHA-256 fingerprint (16 hex chars) for identity/dedup.

    Matches SHERLOCK ``computeContentChecksum`` (artifactIdentity.js:5-13):
    ``sha256(content).digest('hex').slice(0, 16)``.
    """
    if content is None:
        content = ""
    return EvidenceFingerprint(
        algorithm="sha256",
        value=_truncate(_sha256_hex(content)),
        size=len(content.encode("utf-8")),
    )


def artifact_id(source_id_value: str, fingerprint: EvidenceFingerprint) -> str:
    """Deterministic artifact id from source lineage + content fingerprint.

    Preserves the SHERLOCK semantic "artifactId from content checksum + source"
    (INGESTION_EXTRACTION_MAP.md:57) without embedding a Firestore source id.
    """
    if not source_id_value:
        raise ValueError("artifact_id requires a non-empty source_id.")
    digest = _sha256_hex(f"{source_id_value}|{fingerprint.value}")
    return f"artifact_{_truncate(digest)}"


def canonical_id_from_hash(hash_value: str, size: int) -> str:
    """Deterministic canonical id from a content hash + size.

    Canonicalization dedups by content: identical content produces identical
    ``hash``/``size`` and therefore identical ``canonical_id``. This preserves
    SHERLOCK's content-checksum-based identity (``computeContentChecksum``)
    and the CANONICAL stage invariant (INGESTION_ARCHITECTURE.md:80-93) without
    depending on raw text normalization.
    """
    digest = _sha256_hex(f"{hash_value}:{size}")
    return f"canonical_{_truncate(digest)}"


def canonical_id(content: str | None) -> str:
    """Deterministic canonical id from content.

    Equivalent to :func:`canonical_id_from_hash` computed from the content's
    full hash and byte size. Provided so callers with raw content can derive a
    canonical id directly.
    """
    digest = content_hash(content)
    return canonical_id_from_hash(digest.value, digest.size)
