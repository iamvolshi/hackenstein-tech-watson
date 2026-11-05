"""
Number-only Lord slot registry.

ARCHEngine routes to stable numbered containers only. The runtime must not
route by Lord display names, functions, or roles. Those values live in external
container metadata and can change without machine-code changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

VALID_CONTAINER_IDS: tuple[int, ...] = tuple(range(1, 10))


@dataclass(frozen=True, slots=True)
class SlotReference:
    """Machine-owned reference to an external numbered container."""

    container_id: int
    external_path: str
    enabled: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return container_key(self.container_id)


def registered_container_ids() -> tuple[int, ...]:
    """Return the stable Lord container ids known to the machine."""

    return VALID_CONTAINER_IDS


def normalize_container_id(value: int | str) -> int:
    """Normalize a container id and reject anything outside 1-9.

    Numeric strings like "01" are accepted for filesystem references. Names,
    roles, and non-numeric identifiers are intentionally rejected.
    """

    if isinstance(value, bool):
        raise ValueError("container_id must be an integer 1-9, not a boolean")

    if isinstance(value, str):
        stripped = value.strip()
        if not stripped.isdigit():
            raise ValueError("container_id must be numeric")
        normalized = int(stripped)
    elif isinstance(value, int):
        normalized = value
    else:
        raise ValueError("container_id must be an integer or numeric string")

    if normalized not in VALID_CONTAINER_IDS:
        raise ValueError("container_id must be between 1 and 9")

    return normalized


def container_key(container_id: int | str) -> str:
    """Return the two-digit external container key for a valid id."""

    return f"{normalize_container_id(container_id):02d}"


def build_slot_references(base_path: str = "arche_lord_containers") -> tuple[SlotReference, ...]:
    """Build stable slot references for all nine external containers."""

    root = PurePosixPath(base_path)
    return tuple(
        SlotReference(
            container_id=container_id,
            external_path=str(root / container_key(container_id)),
            metadata={"machine_reference": "number_only"},
        )
        for container_id in VALID_CONTAINER_IDS
    )
