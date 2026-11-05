"""Passive shared hold-surface boundary protocol (SHARON boundary).

Architectural law: 'SHARON holds; the sisters act'.
SHARON acts as a passive hold-surface for shared context and state across systems.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Protocol, Sequence, runtime_checkable

from elle._internal import (
    _freeze,
    _require_finite_number,
    _require_mapping,
    _require_non_empty_str,
)


@dataclass(frozen=True)
class SharonHoldItem:
    """A single item maintained on the passive SHARON hold surface."""

    key: str
    payload: Mapping[str, Any]
    hold_namespace: str = "default"
    created_at_epoch: float | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.key, "key must be non-empty")
        _require_non_empty_str(self.hold_namespace, "hold_namespace must be non-empty")
        _require_mapping(self.payload, "payload and metadata must be mappings")
        _require_mapping(self.metadata, "payload and metadata must be mappings")
        object.__setattr__(self, "payload", _freeze(self.payload))
        object.__setattr__(self, "metadata", _freeze(self.metadata))
        if self.created_at_epoch is not None:
            _require_finite_number(self.created_at_epoch, "created_at_epoch must be finite or None")


@runtime_checkable
class SharonHoldSurface(Protocol):
    """Protocol modeling passive hold surface interactions.

    ELLE interacts with SHARON as a consumer and contributor of held context
    without altering SHARON's ownership invariants.
    """

    async def get_held_item(self, key: str, namespace: str = "default") -> Optional[SharonHoldItem]:
        """Retrieve an item from the hold surface."""
        ...

    async def list_held_items(self, namespace: str = "default") -> Sequence[SharonHoldItem]:
        """List all items within a specific namespace on the hold surface."""
        ...

    async def put_held_item(self, item: SharonHoldItem) -> bool:
        """Deposit an item onto the hold surface."""
        ...

    async def release_held_item(self, key: str, namespace: str = "default") -> bool:
        """Release an item from the hold surface."""
        ...
