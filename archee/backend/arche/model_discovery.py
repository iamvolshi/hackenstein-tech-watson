"""
Model discovery primitives for ARCHEngine.

Model discovery records discovered runtimes, local models, and capability notes
for Quartermaster, TRUST Balancer, and Superintendent.

It does not select behavior, route cognition, call models, download models,
serve models, or authorize paid escalation. Discovery observes capability only.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


MODEL_DISCOVERY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for model-discovery records."""
    return datetime.now(UTC).isoformat()


class DiscoverySource(str, Enum):
    """Sources where models or runtimes may be discovered."""

    LOCAL_FILESYSTEM = "local_filesystem"
    LOCAL_API = "local_api"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    LLAMA_CPP = "llama_cpp"
    VLLM = "vllm"
    CUSTOM = "custom"


class CapabilityLevel(str, Enum):
    """Coarse capability level discovered for a model."""

    UNKNOWN = "unknown"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    FRONTIER = "frontier"


@dataclass(slots=True)
class RuntimeCapability:
    """Discovered runtime capability."""

    runtime_id: str = field(default_factory=lambda: str(uuid4()))
    source: DiscoverySource = DiscoverySource.CUSTOM
    available: bool = False
    version: str | None = None
    endpoint: str | None = None
    discovered_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable runtime capability."""
        return asdict(self)


@dataclass(slots=True)
class ModelCandidate:
    """Discovered model candidate."""

    candidate_id: str = field(default_factory=lambda: str(uuid4()))
    model_id: str = ""
    source: DiscoverySource = DiscoverySource.CUSTOM
    display_name: str | None = None
    capability_level: CapabilityLevel = CapabilityLevel.UNKNOWN
    context_window: int | None = None
    local_path: str | None = None
    discovered_at: str = field(default_factory=now_utc_iso)
    capabilities: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model candidate."""
        return asdict(self)


@dataclass(slots=True)
class DiscoveryReport:
    """Operator-visible model discovery report."""

    report_id: str = field(default_factory=lambda: str(uuid4()))
    runtimes: list[RuntimeCapability] = field(default_factory=list)
    candidates: list[ModelCandidate] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable discovery report."""
        return asdict(self)

    def add_runtime(self, runtime: RuntimeCapability) -> RuntimeCapability:
        """Append runtime capability without starting it."""
        self.runtimes.append(runtime)
        return runtime

    def add_candidate(self, candidate: ModelCandidate) -> ModelCandidate:
        """Append model candidate without loading it."""
        self.candidates.append(candidate)
        return candidate


@dataclass(slots=True)
class ModelDiscovery:
    """Inert model discovery surface."""

    discovery_id: str = field(default_factory=lambda: str(uuid4()))
    runtimes: list[RuntimeCapability] = field(default_factory=list)
    candidates: list[ModelCandidate] = field(default_factory=list)
    reports: list[DiscoveryReport] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable discovery surface snapshot."""
        return {
            "discovery_id": self.discovery_id,
            "runtime_count": len(self.runtimes),
            "candidate_count": len(self.candidates),
            "report_count": len(self.reports),
            "metadata": dict(self.metadata),
        }

    def add_runtime(self, runtime: RuntimeCapability) -> RuntimeCapability:
        """Record a discovered runtime without invoking it."""
        self.runtimes.append(runtime)
        return runtime

    def add_candidate(self, candidate: ModelCandidate) -> ModelCandidate:
        """Record a discovered model without loading it."""
        self.candidates.append(candidate)
        return candidate

    def report(self, *, notes: list[str] | None = None, metadata: dict[str, Any] | None = None) -> DiscoveryReport:
        """Create a discovery report from current records."""
        report = DiscoveryReport(
            runtimes=list(self.runtimes),
            candidates=list(self.candidates),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )
        self.reports.append(report)
        return report

    def available_runtimes(self) -> list[RuntimeCapability]:
        """Return runtimes marked available."""
        return [runtime for runtime in self.runtimes if runtime.available]

    def candidates_by_source(self, source: DiscoverySource) -> list[ModelCandidate]:
        """Return candidates from one discovery source."""
        return [candidate for candidate in self.candidates if candidate.source == source]


def create_runtime_capability(
    *,
    source: DiscoverySource = DiscoverySource.CUSTOM,
    available: bool = False,
    version: str | None = None,
    endpoint: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> RuntimeCapability:
    """Create a runtime capability record."""
    return RuntimeCapability(
        source=source,
        available=available,
        version=version,
        endpoint=endpoint,
        metadata=dict(metadata or {}),
    )


def create_model_candidate(
    model_id: str,
    *,
    source: DiscoverySource = DiscoverySource.CUSTOM,
    display_name: str | None = None,
    capability_level: CapabilityLevel = CapabilityLevel.UNKNOWN,
    context_window: int | None = None,
    local_path: str | None = None,
    capabilities: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ModelCandidate:
    """Create a model candidate record."""
    return ModelCandidate(
        model_id=model_id,
        source=source,
        display_name=display_name,
        capability_level=capability_level,
        context_window=context_window,
        local_path=local_path,
        capabilities=list(capabilities or []),
        metadata=dict(metadata or {}),
    )


def create_model_discovery(*, metadata: dict[str, Any] | None = None) -> ModelDiscovery:
    """Create an inert model discovery surface."""
    return ModelDiscovery(metadata=dict(metadata or {}))
