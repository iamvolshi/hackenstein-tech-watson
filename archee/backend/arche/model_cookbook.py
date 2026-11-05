"""
Model cookbook primitives for ARCHEngine.

The cookbook supports Quartermaster with hardware and model-fit records.

It does not route cognition, call models, download models, execute tools, decide
behavior, or override TRUST Balancer. It answers what the system can afford to
run, not what the system should think.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4


MODEL_COOKBOOK_VERSION = "0.1.0"


class ModelRuntimeKind(str, Enum):
    """Known model runtime families."""

    LLAMA_CPP = "llama_cpp"
    VLLM = "vllm"
    OPENROUTER = "openrouter"
    LOCAL_API = "local_api"
    CUSTOM = "custom"


class ModelFitStatus(str, Enum):
    """Fit posture for a model on available hardware."""

    FITS = "fits"
    MARGINAL = "marginal"
    DOES_NOT_FIT = "does_not_fit"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class HardwareProfile:
    """Observed hardware capacity for model planning."""

    profile_id: str = field(default_factory=lambda: str(uuid4()))
    cpu_threads: int | None = None
    system_ram_gb: float | None = None
    gpu_name: str | None = None
    vram_gb: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable hardware profile."""
        return asdict(self)


@dataclass(slots=True)
class ModelRecord:
    """A model candidate known to the cookbook."""

    model_id: str
    display_name: str | None = None
    runtime: ModelRuntimeKind = ModelRuntimeKind.CUSTOM
    quantization: str | None = None
    required_vram_gb: float | None = None
    required_ram_gb: float | None = None
    context_window: int | None = None
    cost_per_million_tokens_usd: float | None = None
    capabilities: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model record."""
        return asdict(self)


@dataclass(slots=True)
class ModelFit:
    """Fit assessment for one model on one hardware profile."""

    fit_id: str = field(default_factory=lambda: str(uuid4()))
    model_id: str = ""
    profile_id: str | None = None
    status: ModelFitStatus = ModelFitStatus.UNKNOWN
    reason: str = "fit not evaluated"
    estimated_headroom_gb: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable model fit record."""
        return asdict(self)


@dataclass(slots=True)
class ModelRecommendation:
    """Cookbook recommendation for resource planning."""

    recommendation_id: str = field(default_factory=lambda: str(uuid4()))
    model_id: str = ""
    fit: ModelFit | None = None
    rank: int = 0
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable recommendation."""
        return asdict(self)


@dataclass(slots=True)
class ModelCookbook:
    """Inert model planning surface.

    The cookbook records model inventory and fit recommendations. It does not
    perform downloads, start servers, or select behavior.
    """

    cookbook_id: str = field(default_factory=lambda: str(uuid4()))
    hardware: HardwareProfile = field(default_factory=HardwareProfile)
    models: dict[str, ModelRecord] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable cookbook snapshot."""
        return {
            "cookbook_id": self.cookbook_id,
            "hardware": self.hardware.as_dict(),
            "model_count": len(self.models),
            "metadata": dict(self.metadata),
        }

    def add_model(self, model: ModelRecord) -> ModelRecord:
        """Register a model candidate without downloading or serving it."""
        self.models[model.model_id] = model
        return model

    def assess_fit(self, model: ModelRecord) -> ModelFit:
        """Assess whether a model appears to fit the current hardware profile."""
        if model.required_vram_gb is not None and self.hardware.vram_gb is not None:
            headroom = self.hardware.vram_gb - model.required_vram_gb
            if headroom >= 1.0:
                return ModelFit(
                    model_id=model.model_id,
                    profile_id=self.hardware.profile_id,
                    status=ModelFitStatus.FITS,
                    reason="required VRAM fits available VRAM",
                    estimated_headroom_gb=headroom,
                )
            if headroom >= 0:
                return ModelFit(
                    model_id=model.model_id,
                    profile_id=self.hardware.profile_id,
                    status=ModelFitStatus.MARGINAL,
                    reason="required VRAM fits with low headroom",
                    estimated_headroom_gb=headroom,
                )
            return ModelFit(
                model_id=model.model_id,
                profile_id=self.hardware.profile_id,
                status=ModelFitStatus.DOES_NOT_FIT,
                reason="required VRAM exceeds available VRAM",
                estimated_headroom_gb=headroom,
            )

        if model.required_ram_gb is not None and self.hardware.system_ram_gb is not None:
            headroom = self.hardware.system_ram_gb - model.required_ram_gb
            if headroom >= 2.0:
                return ModelFit(
                    model_id=model.model_id,
                    profile_id=self.hardware.profile_id,
                    status=ModelFitStatus.FITS,
                    reason="required RAM fits available RAM",
                    estimated_headroom_gb=headroom,
                )
            if headroom >= 0:
                return ModelFit(
                    model_id=model.model_id,
                    profile_id=self.hardware.profile_id,
                    status=ModelFitStatus.MARGINAL,
                    reason="required RAM fits with low headroom",
                    estimated_headroom_gb=headroom,
                )
            return ModelFit(
                model_id=model.model_id,
                profile_id=self.hardware.profile_id,
                status=ModelFitStatus.DOES_NOT_FIT,
                reason="required RAM exceeds available RAM",
                estimated_headroom_gb=headroom,
            )

        return ModelFit(
            model_id=model.model_id,
            profile_id=self.hardware.profile_id,
            status=ModelFitStatus.UNKNOWN,
            reason="missing model or hardware capacity data",
        )

    def recommend(self, *, limit: int | None = None) -> list[ModelRecommendation]:
        """Return fit-ranked model recommendations without routing cognition."""
        status_rank = {
            ModelFitStatus.FITS: 0,
            ModelFitStatus.MARGINAL: 1,
            ModelFitStatus.UNKNOWN: 2,
            ModelFitStatus.DOES_NOT_FIT: 3,
        }
        fits = [(model, self.assess_fit(model)) for model in self.models.values()]
        fits.sort(
            key=lambda pair: (
                status_rank[pair[1].status],
                -(pair[1].estimated_headroom_gb or 0),
                pair[0].model_id,
            )
        )
        if limit is not None:
            fits = fits[:limit]
        return [
            ModelRecommendation(
                model_id=model.model_id,
                fit=fit,
                rank=index + 1,
                reason=fit.reason,
            )
            for index, (model, fit) in enumerate(fits)
        ]


def create_hardware_profile(
    *,
    cpu_threads: int | None = None,
    system_ram_gb: float | None = None,
    gpu_name: str | None = None,
    vram_gb: float | None = None,
    metadata: dict[str, Any] | None = None,
) -> HardwareProfile:
    """Create a hardware profile record."""
    return HardwareProfile(
        cpu_threads=cpu_threads,
        system_ram_gb=system_ram_gb,
        gpu_name=gpu_name,
        vram_gb=vram_gb,
        metadata=dict(metadata or {}),
    )


def create_model_record(
    model_id: str,
    *,
    display_name: str | None = None,
    runtime: ModelRuntimeKind = ModelRuntimeKind.CUSTOM,
    quantization: str | None = None,
    required_vram_gb: float | None = None,
    required_ram_gb: float | None = None,
    context_window: int | None = None,
    cost_per_million_tokens_usd: float | None = None,
    capabilities: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ModelRecord:
    """Create a model inventory record."""
    return ModelRecord(
        model_id=model_id,
        display_name=display_name,
        runtime=runtime,
        quantization=quantization,
        required_vram_gb=required_vram_gb,
        required_ram_gb=required_ram_gb,
        context_window=context_window,
        cost_per_million_tokens_usd=cost_per_million_tokens_usd,
        capabilities=list(capabilities or []),
        metadata=dict(metadata or {}),
    )


def create_model_cookbook(
    *,
    hardware: HardwareProfile | None = None,
    metadata: dict[str, Any] | None = None,
) -> ModelCookbook:
    """Create an inert model cookbook surface."""
    return ModelCookbook(
        hardware=hardware or HardwareProfile(),
        metadata=dict(metadata or {}),
    )
