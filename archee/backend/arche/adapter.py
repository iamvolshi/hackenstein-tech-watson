"""
Adapter continent primitives for ARCHEngine.

Adapters record translation boundaries between resolved capabilities and outside
world surfaces. They do not decide behavior, grant permission, execute tools,
perform side effects, call models, mutate workspace, or write archives.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from .capability import Capability, CapabilityRequest


ADAPTER_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for adapter-continent records."""
    return datetime.now(UTC).isoformat()


class AdapterKind(str, Enum):
    """Kinds of world-facing adapters the engine may describe."""

    SHELL = "shell"
    MCP = "mcp"
    LOCAL_MODEL = "local_model"
    MEMORY = "memory"
    RECALL = "recall"
    WORKSPACE = "workspace"
    ARCHIVE = "archive"
    UNKNOWN = "unknown"


class AdapterStatus(str, Enum):
    """Availability posture for an adapter."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class AdapterResultStatus(str, Enum):
    """Translation status for an adapter request."""

    TRANSLATED = "translated"
    UNSUPPORTED = "unsupported"
    UNAVAILABLE = "unavailable"
    UNKNOWN_ADAPTER = "unknown_adapter"


@dataclass(slots=True)
class Adapter:
    """A known translation boundary for a capability.

    Adapter records how to speak outward. It does not perform the outward call.
    """

    adapter_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    kind: AdapterKind = AdapterKind.UNKNOWN
    description: str = ""
    status: AdapterStatus = AdapterStatus.UNKNOWN
    supported_capability_kinds: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable adapter snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AdapterRequest:
    """A request to translate a resolved capability outward."""

    request_id: str = field(default_factory=lambda: str(uuid4()))
    adapter_name: str = ""
    subject: str = ""
    capability: Capability | None = None
    capability_request: CapabilityRequest | None = None
    proposed_payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable adapter request snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AdapterResult:
    """Inert result of translating an adapter request."""

    result_id: str = field(default_factory=lambda: str(uuid4()))
    request_id: str = ""
    adapter_name: str = ""
    status: AdapterResultStatus = AdapterResultStatus.UNKNOWN_ADAPTER
    translated_payload: dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable adapter result snapshot."""
        return asdict(self)


@dataclass(slots=True)
class AdapterSurface:
    """Inert adapter registry and translation surface.

    The surface records adapter requests and translation results. It does not
    perform translated payloads.
    """

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    adapters: dict[str, Adapter] = field(default_factory=dict)
    requests: list[AdapterRequest] = field(default_factory=list)
    results: list[AdapterResult] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable adapter-surface snapshot."""
        return {
            "surface_id": self.surface_id,
            "adapter_count": len(self.adapters),
            "request_count": len(self.requests),
            "result_count": len(self.results),
            "metadata": dict(self.metadata),
        }

    def register(self, adapter: Adapter) -> Adapter:
        """Register an adapter without granting permission or executing it."""
        self.adapters[adapter.name] = adapter
        return adapter

    def request(self, request: AdapterRequest) -> AdapterRequest:
        """Record an adapter request without performing translation effects."""
        self.requests.append(request)
        return request

    def translate(self, request: AdapterRequest) -> AdapterResult:
        """Translate a request into an inert payload for a downstream runner."""
        adapter = self.adapters.get(request.adapter_name)
        if adapter is None:
            result = AdapterResult(
                request_id=request.request_id,
                adapter_name=request.adapter_name,
                status=AdapterResultStatus.UNKNOWN_ADAPTER,
                reason="unknown adapter",
            )
        elif adapter.status == AdapterStatus.UNAVAILABLE:
            result = AdapterResult(
                request_id=request.request_id,
                adapter_name=request.adapter_name,
                status=AdapterResultStatus.UNAVAILABLE,
                reason="adapter unavailable",
            )
        elif (
            request.capability is not None
            and adapter.supported_capability_kinds
            and request.capability.kind.value not in adapter.supported_capability_kinds
        ):
            result = AdapterResult(
                request_id=request.request_id,
                adapter_name=request.adapter_name,
                status=AdapterResultStatus.UNSUPPORTED,
                reason="capability kind not supported by adapter",
            )
        else:
            result = AdapterResult(
                request_id=request.request_id,
                adapter_name=request.adapter_name,
                status=AdapterResultStatus.TRANSLATED,
                translated_payload={
                    "adapter": adapter.name,
                    "kind": adapter.kind.value,
                    "subject": request.subject,
                    "payload": dict(request.proposed_payload),
                },
                reason="adapter translation recorded",
            )
        self.results.append(result)
        return result


def create_adapter(
    name: str,
    *,
    kind: AdapterKind = AdapterKind.UNKNOWN,
    description: str = "",
    status: AdapterStatus = AdapterStatus.UNKNOWN,
    supported_capability_kinds: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Adapter:
    """Create an adapter record."""
    return Adapter(
        name=name,
        kind=kind,
        description=description,
        status=status,
        supported_capability_kinds=list(supported_capability_kinds or []),
        metadata=dict(metadata or {}),
    )


def create_adapter_request(
    adapter_name: str,
    subject: str,
    *,
    capability: Capability | None = None,
    capability_request: CapabilityRequest | None = None,
    proposed_payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AdapterRequest:
    """Create an adapter request without executing it."""
    return AdapterRequest(
        adapter_name=adapter_name,
        subject=subject,
        capability=capability,
        capability_request=capability_request,
        proposed_payload=dict(proposed_payload or {}),
        metadata=dict(metadata or {}),
    )


def create_adapter_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> AdapterSurface:
    """Create an inert adapter surface."""
    return AdapterSurface(metadata=dict(metadata or {}))
