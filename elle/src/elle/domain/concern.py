"""Attentional authorization Concern domain model.

A Concern authorizes ELLE to pay attention to a specific dimension of possible
improvement or developmental potential, rather than asserting a defect or accusation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

from elle._internal import (
    _freeze,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
    _sequence,
)


@dataclass(frozen=True, slots=True)
class Concern:
    """Authorization to allocate attention and developmental scrutiny.

    A Concern defines an approved dimension of observation and developmental
    curation. It acts as an attentional filter authorizing Procedures to evaluate
    developmental material.
    """

    concern_id: str
    name: str
    description: str
    dimension: str
    enabled: bool = True
    tags: tuple[str, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(
            self.concern_id, "concern_id, name, and dimension must be non-empty"
        )
        _require_non_blank_str(self.name, "concern_id, name, and dimension must be non-empty")
        _require_non_blank_str(
            self.dimension, "concern_id, name, and dimension must be non-empty"
        )
        object.__setattr__(self, "tags", _sequence(self.tags, "tags"))
        if any(not isinstance(tag, str) for tag in self.tags):
            raise TypeError("tags must contain strings")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @classmethod
    def create(
        cls,
        name: str,
        dimension: str,
        description: str,
        enabled: bool = True,
        tags: Optional[Sequence[str]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        concern_id: Optional[str] = None,
    ) -> Concern:
        """Factory method to construct a Concern authorization."""
        if concern_id is not None:
            _require_non_empty_str(concern_id, "concern_id must be non-empty when provided")
        return cls(
            concern_id=concern_id if concern_id is not None else str(uuid.uuid4()),
            name=name,
            dimension=dimension,
            description=description,
            enabled=enabled,
            tags=_sequence(tags, "tags") if tags is not None else (),
            metadata=dict(metadata) if metadata is not None else {},
        )

    def with_enabled(self, enabled: bool) -> Concern:
        """Return a copy of the Concern with altered enabled status."""
        return Concern(
            concern_id=self.concern_id,
            name=self.name,
            description=self.description,
            dimension=self.dimension,
            enabled=enabled,
            tags=self.tags,
            metadata=dict(self.metadata),
        )
