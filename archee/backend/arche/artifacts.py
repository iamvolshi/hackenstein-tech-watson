"""
Artifact manifest primitives for ARCHEngine.

Artifacts are content-bearing objects.
Manifests are wrappers that carry identity, display, filing, and relationship
metadata without mutating the artifact content itself.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4


ARTIFACTS_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for artifact records."""
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class ArtifactManifest:
    """Metadata wrapper for an artifact.

    Visual identity belongs here, not inside the artifact content.
    """

    artifact_id: str = field(default_factory=lambda: str(uuid4()))
    title: str = "Untitled"
    artifact_type: str = "document"
    icon: str = "📄"
    color: str = "bronze"
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    tags: list[str] = field(default_factory=list)
    parent_artifact_id: str | None = None
    pinned: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable artifact manifest snapshot."""
        return asdict(self)


@dataclass(slots=True)
class ArtifactRecord:
    """Content-bearing artifact paired with its manifest."""

    manifest: ArtifactManifest
    content: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable artifact record snapshot."""
        return asdict(self)


def create_artifact_manifest(
    title: str,
    *,
    artifact_type: str = "document",
    icon: str = "📄",
    color: str = "bronze",
    tags: list[str] | None = None,
    parent_artifact_id: str | None = None,
    pinned: bool = False,
    metadata: dict[str, Any] | None = None,
) -> ArtifactManifest:
    """Create a manifest without embedding display choices in artifact content."""
    return ArtifactManifest(
        title=title,
        artifact_type=artifact_type,
        icon=icon,
        color=color,
        tags=list(tags or []),
        parent_artifact_id=parent_artifact_id,
        pinned=pinned,
        metadata=dict(metadata or {}),
    )


def create_artifact_record(
    title: str,
    content: str,
    *,
    artifact_type: str = "document",
    icon: str = "📄",
    color: str = "bronze",
    tags: list[str] | None = None,
    parent_artifact_id: str | None = None,
    pinned: bool = False,
    metadata: dict[str, Any] | None = None,
) -> ArtifactRecord:
    """Create an artifact record with separate manifest and content."""
    manifest = create_artifact_manifest(
        title,
        artifact_type=artifact_type,
        icon=icon,
        color=color,
        tags=tags,
        parent_artifact_id=parent_artifact_id,
        pinned=pinned,
        metadata=metadata,
    )
    return ArtifactRecord(manifest=manifest, content=content)
