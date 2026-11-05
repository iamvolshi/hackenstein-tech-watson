"""Procedure domain model for developmental assessment.

A Procedure represents an executable or evaluative logic unit that checks applicability
before spending cognition and produces an attributable Assessment over developmental material.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from elle._internal import (
    _freeze,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
)
from elle.domain.assessment import Assessment


@dataclass(frozen=True, slots=True)
class ProcedureDescriptor:
    """Immutable metadata descriptor for a developmental procedure."""

    procedure_id: str
    name: str
    concern_id: str
    description: str
    version: str = "1.0.0"
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(
            self.procedure_id, "procedure_id, name, and concern_id must be non-empty"
        )
        _require_non_blank_str(self.name, "procedure_id, name, and concern_id must be non-empty")
        _require_non_empty_str(
            self.concern_id, "procedure_id, name, and concern_id must be non-empty"
        )
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    def __hash__(self) -> int:
        return hash((self.procedure_id, self.name, self.concern_id, self.description, self.version))


class Procedure(ABC):
    """Abstract base class for all developmental evaluation procedures.

    Procedures enforce applicability gates (`is_applicable`) before any cognitive
    or computational resources are allocated, and produce immutable `Assessment`s.
    """

    def __init__(
        self,
        procedure_id: Optional[str] = None,
        name: Optional[str] = None,
        concern_id: Optional[str] = None,
        description: Optional[str] = None,
        version: str = "1.0.0",
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> None:
        for label, value in (
            ("procedure_id", procedure_id),
            ("name", name),
            ("concern_id", concern_id),
            ("description", description),
            ("version", version),
        ):
            if value is not None:
                _require_non_blank_str(value, f"{label} must be a non-empty string when provided")
        if metadata is not None:
            _require_mapping(metadata, "metadata must be a mapping or None")
        self._descriptor = ProcedureDescriptor(
            procedure_id=procedure_id or str(uuid.uuid4()),
            name=name or self.__class__.__name__,
            concern_id=concern_id or "unassigned",
            description=description or (self.__doc__ or "").strip(),
            version=version,
            metadata=metadata or {},
        )

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_descriptor" and hasattr(self, "_descriptor"):
            raise AttributeError("Procedure descriptor is immutable")
        object.__setattr__(self, name, value)

    @property
    def descriptor(self) -> ProcedureDescriptor:
        return self._descriptor

    @property
    def procedure_id(self) -> str:
        return self._descriptor.procedure_id

    @property
    def concern_id(self) -> str:
        return self._descriptor.concern_id

    @property
    def name(self) -> str:
        return self._descriptor.name

    @property
    def description(self) -> str:
        return self._descriptor.description

    @abstractmethod
    def is_applicable(self, parcel: Any) -> bool:
        """Determine whether the procedure is applicable to the given material.

        Checking applicability must be computationally lightweight to avoid
        unnecessary cognitive spending on inapplicable developmental items.
        """
        raise NotImplementedError

    @abstractmethod
    def evaluate(self, parcel: Any, **context: Any) -> Assessment:
        """Evaluate the applicable parcel and produce an attributable Assessment."""
        raise NotImplementedError
