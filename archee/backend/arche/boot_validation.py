"""
Boot validation primitives for ARCHEngine.

Boot validation checks the inert architecture manifest before future runtime
wiring begins. It validates shape, duplicates, ordering, and required layers.

It does not import subsystem modules, run pipeline stages, enforce authority,
call models, or execute behavior.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .manifest import ArchitectureManifest, default_architecture_manifest


BOOT_VALIDATION_VERSION = "0.1.1"

REQUIRED_LAYER_IDS = (
    "constitution",
    "governance",
    "packet",
    "language",
    "attention",
    "chamber",
    "pressure",
    "whisperers",
    "myth",
    "state_mode",
    "core",
    "quartermaster",
    "freemap",
    "routing_bridge",
    "trust_balancer",
    "model",
    "delivery_trace",
    "delivery_room",
    "cooling_manager",
    "seeds",
    "archive",
    "turn_trace",
    "cartridge",
)


@dataclass(slots=True)
class BootValidationIssue:
    """Shape issue discovered during manifest validation."""

    issue_id: str = field(default_factory=lambda: str(uuid4()))
    severity: str = "warning"
    code: str = "UNKNOWN"
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable boot validation issue."""
        return asdict(self)


@dataclass(slots=True)
class BootValidationReport:
    """Result of inert architecture manifest validation."""

    report_id: str = field(default_factory=lambda: str(uuid4()))
    valid: bool = True
    manifest_version: str | None = None
    architecture_revision: str | None = None
    issues: list[BootValidationIssue] = field(default_factory=list)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable boot validation report."""
        return asdict(self)


def validate_manifest(manifest: ArchitectureManifest | None = None) -> BootValidationReport:
    """Validate manifest shape without importing or executing subsystems."""
    manifest = manifest or default_architecture_manifest()
    issues: list[BootValidationIssue] = []

    layer_ids = [layer.layer_id for layer in manifest.layers]
    seen: set[str] = set()
    duplicates: set[str] = set()
    for layer_id in layer_ids:
        if layer_id in seen:
            duplicates.add(layer_id)
        seen.add(layer_id)

    for duplicate in sorted(duplicates):
        issues.append(
            BootValidationIssue(
                severity="error",
                code="DUPLICATE_LAYER_ID",
                message=f"Duplicate architecture layer id: {duplicate}",
            )
        )

    for required in REQUIRED_LAYER_IDS:
        if required not in seen:
            issues.append(
                BootValidationIssue(
                    severity="error",
                    code="MISSING_REQUIRED_LAYER",
                    message=f"Missing required architecture layer: {required}",
                )
            )

    stage_orders = [layer.stage_order for layer in manifest.layers]
    if stage_orders != sorted(stage_orders):
        issues.append(
            BootValidationIssue(
                severity="warning",
                code="NON_MONOTONIC_STAGE_ORDER",
                message="Architecture layer stage_order values are not sorted.",
            )
        )

    return BootValidationReport(
        valid=not any(issue.severity == "error" for issue in issues),
        manifest_version=manifest.version,
        architecture_revision=manifest.revision,
        issues=issues,
    )
