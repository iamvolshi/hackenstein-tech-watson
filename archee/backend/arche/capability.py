"""
Capability continent primitives for ARCHEngine.

Capability records what can be done after behavior commitment and before
permission review or execution. It does not decide what should be done, grant
permission, perform side effects, call models, mutate workspace, or write
archives.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


CAPABILITY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for capability-continent records."""
    return datetime.now(UTC).isoformat()


class CapabilityKind(str, Enum):
    """Kinds of capabilities the engine may know how to request."""

    TOOL = "tool"
    LOCAL_MODEL = "local_model"
    MCP_RESOURCE = "mcp_resource"
    SHELL = "shell"
    MEMORY_SURFACE = "memory_surface"
    RECALL_SURFACE = "recall_surface"
    WORKSPACE_SURFACE = "workspace_surface"
    ARCHIVE_SURFACE = "archive_surface"
    UNKNOWN = "unknown"


class CapabilityStatus(str, Enum):
    """Availability posture for a known capability."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    REQUIRES_PERMISSION = "requires_permission"
    UNKNOWN = "unknown"


class CapabilityResolutionStatus(str, Enum):
    """Resolution status for a capability request."""

    RESOLVED = "resolved"
    UNKNOWN_CAPABILITY = "unknown_capability"
    UNAVAILABLE = "unavailable"
    REQUIRES_PERMISSION = "requires_permission"


@dataclass(slots=True)
class Capability:
    """A known engine capability.

    A capability represents what can be requested. It does not imply authority
    to use the capability.
    """

    capability_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    kind: CapabilityKind = CapabilityKind.UNKNOWN
    description: str = ""
    status: CapabilityStatus = CapabilityStatus.UNKNOWN
    adapter: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable capability snapshot."""
        return asdict(self)


@dataclass(slots=True)
class CapabilityRequest:
    """A request for something the engine may be able to do."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    capability_name: str = ""
    subject: str = ""
    actor: str | None = None
    purpose: str = ""
    proposed_payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable capability request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class CapabilityResolution:
    """Inert record describing whether a capability request can be routed."""

    resolution_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str = ""
    capability_name: str = ""
    status: CapabilityResolutionStatus = CapabilityResolutionStatus.UNKNOWN_CAPABILITY
    capability: Capability | None = None
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable capability resolution snapshot."""
        return asdict(self)


@dataclass(slots=True)
class CapabilityLayer:
    """Inert capability boundary.

    The layer records what can be requested and how requests resolve. It does
    not authorize requests or execute them.
    """

    layer_id: str = field(default_factory=lambda: str(uuid4()))
    capabilities: dict[str, Capability] = field(default_factory=dict)
    requests: list[CapabilityRequest] = field(default_factory=list)
    resolutions: list[CapabilityResolution] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable capability-layer snapshot."""
        return {
            "layer_id": self.layer_id,
            "capability_count": len(self.capabilities),
            "request_count": len(self.requests),
            "resolution_count": len(self.resolutions),
            "metadata": dict(self.metadata),
        }

    def register(self, capability: Capability) -> Capability:
        """Register a capability without granting permission to use it."""
        self.capabilities[capability.name] = capability
        return capability

    def request(self, request: CapabilityRequest) -> CapabilityRequest:
        """Record a capability request without authorizing or executing it."""
        self.requests.append(request)
        return request

    def resolve(self, request: CapabilityRequest) -> CapabilityResolution:
        """Resolve whether a requested capability is known and available."""
        capability = self.capabilities.get(request.capability_name)
        if capability is None:
            resolution = CapabilityResolution(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=CapabilityResolutionStatus.UNKNOWN_CAPABILITY,
                reason="unknown capability",
            )
        elif capability.status == CapabilityStatus.UNAVAILABLE:
            resolution = CapabilityResolution(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=CapabilityResolutionStatus.UNAVAILABLE,
                capability=capability,
                reason="capability unavailable",
            )
        elif capability.status == CapabilityStatus.REQUIRES_PERMISSION:
            resolution = CapabilityResolution(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=CapabilityResolutionStatus.REQUIRES_PERMISSION,
                capability=capability,
                reason="capability requires permission review",
            )
        else:
            resolution = CapabilityResolution(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=CapabilityResolutionStatus.RESOLVED,
                capability=capability,
                reason="capability available",
            )
        self.resolutions.append(resolution)
        return resolution


def create_capability(
    name: str,
    *,
    kind: CapabilityKind = CapabilityKind.UNKNOWN,
    description: str = "",
    status: CapabilityStatus = CapabilityStatus.UNKNOWN,
    adapter: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Capability:
    """Create a capability record."""
    return Capability(
        name=name,
        kind=kind,
        description=description,
        status=status,
        adapter=adapter,
        metadata=dict(metadata or {}),
    )


def create_capability_request(
    capability_name: str,
    subject: str,
    *,
    actor: str | None = None,
    purpose: str = "",
    proposed_payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> CapabilityRequest:
    """Create a capability request without authorizing or executing it."""
    return CapabilityRequest(
        capability_name=capability_name,
        subject=subject,
        actor=actor,
        purpose=purpose,
        proposed_payload=dict(proposed_payload or {}),
        metadata=dict(metadata or {}),
    )


def create_capability_layer(
    *,
    metadata: dict[str, Any] | None = None,
) -> CapabilityLayer:
    """Create an inert capability layer."""
    return CapabilityLayer(metadata=dict(metadata or {}))
