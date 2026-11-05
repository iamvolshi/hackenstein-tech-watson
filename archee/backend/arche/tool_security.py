"""
Tool security primitives for ARCHEngine.

Tool security records capability requests, permission checks, and audit results.

It does not decide behavior, execute tools, grant authority by itself, mutate
world state, or bypass Tribunal. Capability does not imply permission.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


TOOL_SECURITY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for tool-security records."""
    return datetime.now(UTC).isoformat()


class ToolRiskLevel(str, Enum):
    """Risk posture for a capability or tool request."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class ToolPermissionStatus(str, Enum):
    """Permission status for a tool request."""

    PROPOSED = "proposed"
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    REQUIRES_REVIEW = "requires_review"


@dataclass(slots=True)
class ToolCapability:
    """A known executable capability."""

    capability_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    risk_level: ToolRiskLevel = ToolRiskLevel.UNKNOWN
    allowed_subjects: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable capability."""
        return asdict(self)


@dataclass(slots=True)
class ToolRequest:
    """A request to use one capability after behavior commitment."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    capability_name: str = ""
    subject: str = ""
    actor: str | None = None
    purpose: str = ""
    proposed_payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable request."""
        return asdict(self)


@dataclass(slots=True)
class PermissionCheck:
    """Result of checking a tool request against known capability policy."""

    check_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str = ""
    capability_name: str = ""
    status: ToolPermissionStatus = ToolPermissionStatus.PROPOSED
    risk_level: ToolRiskLevel = ToolRiskLevel.UNKNOWN
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable permission check."""
        return asdict(self)


@dataclass(slots=True)
class ToolSecuritySurface:
    """Inert capability security boundary."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    capabilities: dict[str, ToolCapability] = field(default_factory=dict)
    requests: list[ToolRequest] = field(default_factory=list)
    checks: list[PermissionCheck] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable tool-security snapshot."""
        return {
            "surface_id": self.surface_id,
            "capability_count": len(self.capabilities),
            "request_count": len(self.requests),
            "check_count": len(self.checks),
            "metadata": dict(self.metadata),
        }

    def register(self, capability: ToolCapability) -> ToolCapability:
        """Register a capability without granting permission to use it."""
        self.capabilities[capability.name] = capability
        return capability

    def request(self, request: ToolRequest) -> ToolRequest:
        """Record a tool request without executing it."""
        self.requests.append(request)
        return request

    def check(self, request: ToolRequest) -> PermissionCheck:
        """Check a request against known capability metadata."""
        capability = self.capabilities.get(request.capability_name)
        if capability is None:
            check = PermissionCheck(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=ToolPermissionStatus.BLOCKED,
                reason="unknown capability",
            )
        elif capability.risk_level in {ToolRiskLevel.HIGH, ToolRiskLevel.CRITICAL}:
            check = PermissionCheck(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=ToolPermissionStatus.REQUIRES_REVIEW,
                risk_level=capability.risk_level,
                reason="high-risk capability requires review",
            )
        elif capability.allowed_subjects and request.subject not in capability.allowed_subjects:
            check = PermissionCheck(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=ToolPermissionStatus.BLOCKED,
                risk_level=capability.risk_level,
                reason="subject not allowed for capability",
            )
        else:
            check = PermissionCheck(
                request_id=request.request_id,
                capability_name=request.capability_name,
                status=ToolPermissionStatus.ALLOWED,
                risk_level=capability.risk_level,
                reason="capability metadata permits request",
            )
        self.checks.append(check)
        return check


def create_tool_capability(
    name: str,
    *,
    description: str = "",
    risk_level: ToolRiskLevel = ToolRiskLevel.UNKNOWN,
    allowed_subjects: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ToolCapability:
    """Create a capability record."""
    return ToolCapability(
        name=name,
        description=description,
        risk_level=risk_level,
        allowed_subjects=list(allowed_subjects or []),
        metadata=dict(metadata or {}),
    )


def create_tool_request(
    capability_name: str,
    subject: str,
    *,
    actor: str | None = None,
    purpose: str = "",
    proposed_payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ToolRequest:
    """Create a tool request without executing it."""
    return ToolRequest(
        capability_name=capability_name,
        subject=subject,
        actor=actor,
        purpose=purpose,
        proposed_payload=dict(proposed_payload or {}),
        metadata=dict(metadata or {}),
    )


def create_tool_security_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> ToolSecuritySurface:
    """Create an inert tool-security surface."""
    return ToolSecuritySurface(metadata=dict(metadata or {}))
