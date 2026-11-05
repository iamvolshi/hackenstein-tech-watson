"""
External numbered Lord container loader.

This loader reads container configuration by number only. It may pass display
metadata through for admin/UI layers, but machine routing and validation must
not depend on display names or role labels.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from backend.arche.lord_runtime.slot_registry import container_key, normalize_container_id


@dataclass(frozen=True, slots=True)
class ContainerConfig:
    """External configuration resolved for one numbered container."""

    container_id: int
    enabled: bool
    version: str
    prompt_path: str | None = None
    thresholds: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    activation: dict[str, Any] = field(default_factory=dict)
    display_metadata: dict[str, Any] = field(default_factory=dict)
    source_path: str | None = None
    fallback_used: bool = False
    errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ContainerLoadResult:
    config: ContainerConfig
    source: str
    fallback_used: bool


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return data


def _safe_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    return default


def fallback_container_config(container_id: int | str, reason: str) -> ContainerConfig:
    """Return a disabled fallback config for missing or malformed containers."""

    normalized = normalize_container_id(container_id)
    return ContainerConfig(
        container_id=normalized,
        enabled=False,
        version="0.0.0",
        fallback_used=True,
        errors=(reason,),
    )


def load_container_config(base_path: str | Path, container_id: int | str) -> ContainerLoadResult:
    """Load external config for one numbered container.

    Expected optional files:
    - manifest.json
    - activation.json
    - thresholds.json
    - output_schema.json
    - display.json

    The display file is carried as metadata only and is not required.
    """

    normalized = normalize_container_id(container_id)
    container_path = Path(base_path) / container_key(normalized)

    if not container_path.exists():
        config = fallback_container_config(normalized, "container_path_missing")
        return ContainerLoadResult(config=config, source="fallback", fallback_used=True)

    try:
        manifest = _read_json(container_path / "manifest.json")
        activation = _read_json(container_path / "activation.json")
        thresholds = _read_json(container_path / "thresholds.json")
        output_schema = _read_json(container_path / "output_schema.json")
        display = _read_json(container_path / "display.json")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        config = fallback_container_config(normalized, f"container_config_invalid: {exc}")
        return ContainerLoadResult(config=config, source="fallback", fallback_used=True)

    manifest_id = manifest.get("container_id", normalized)
    try:
        manifest_container_id = normalize_container_id(manifest_id)
    except ValueError as exc:
        config = fallback_container_config(normalized, f"manifest_container_id_invalid: {exc}")
        return ContainerLoadResult(config=config, source="fallback", fallback_used=True)

    if manifest_container_id != normalized:
        config = fallback_container_config(normalized, "manifest_container_id_mismatch")
        return ContainerLoadResult(config=config, source="fallback", fallback_used=True)

    prompt_path = manifest.get("prompt_path")
    if prompt_path is not None:
        prompt_path = str(prompt_path)

    config = ContainerConfig(
        container_id=normalized,
        enabled=_safe_bool(manifest.get("enabled"), True),
        version=str(manifest.get("version", "0.1.0")),
        prompt_path=prompt_path,
        thresholds=thresholds,
        output_schema=output_schema,
        activation=activation,
        display_metadata=display,
        source_path=str(container_path),
        fallback_used=False,
        errors=(),
    )
    return ContainerLoadResult(config=config, source="external_container", fallback_used=False)


def load_all_container_configs(base_path: str | Path) -> tuple[ContainerLoadResult, ...]:
    """Load all nine external containers by number."""

    return tuple(load_container_config(base_path, container_id) for container_id in range(1, 10))


def display_metadata_is_machine_safe(display_metadata: Mapping[str, Any]) -> bool:
    """Return true for any display metadata object.

    This intentionally performs no semantic routing checks because display
    values are not machine identifiers. The only machine safety rule is that
    callers must not use display values for routing or packet validation.
    """

    return isinstance(display_metadata, Mapping)
