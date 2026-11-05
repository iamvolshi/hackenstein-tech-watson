"""Cognitive provider boundary protocol decoupling LLM cognition and completion from ELLE semantics."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from elle._internal import (
    _freeze,
    _require_finite_number,
    _require_instance,
    _require_mapping,
    _require_non_negative_int,
    _sequence,
)


class CognitiveRole(str, Enum):
    """Role of a message participant in a cognitive interaction."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    DEVELOPER = "developer"


@dataclass(frozen=True)
class CognitiveMessage:
    """A message payload passed to or received from a cognitive provider."""

    role: CognitiveRole
    content: str
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_instance(
            self.role, CognitiveRole, "role must be CognitiveRole and content must be a string"
        )
        _require_instance(self.content, str, "role must be CognitiveRole and content must be a string")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))


@dataclass(frozen=True)
class CognitiveUsage:
    """Resource usage statistics for a cognitive execution."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float | None = None

    def __post_init__(self) -> None:
        for name in ("prompt_tokens", "completion_tokens", "total_tokens"):
            _require_non_negative_int(getattr(self, name), f"{name} must be a non-negative integer")
        if self.estimated_cost_usd is not None:
            _require_finite_number(
                self.estimated_cost_usd, "estimated_cost_usd must be non-negative or None"
            )
            if self.estimated_cost_usd < 0:
                raise ValueError("estimated_cost_usd must be non-negative or None")
        if self.total_tokens not in (0, self.prompt_tokens + self.completion_tokens):
            raise ValueError("total_tokens must equal prompt_tokens + completion_tokens")


@dataclass(frozen=True)
class CognitiveRequest:
    """Provider-independent cognitive completion request."""

    messages: Sequence[CognitiveMessage]
    temperature: float = 0.0
    max_tokens: int | None = None
    stop_sequences: Sequence[str] = field(default_factory=tuple)
    extra_parameters: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "messages", _sequence(self.messages, "messages"))
        object.__setattr__(self, "stop_sequences", _sequence(self.stop_sequences, "stop_sequences"))
        if not self.messages or any(not isinstance(msg, CognitiveMessage) for msg in self.messages):
            raise ValueError("messages must contain at least one CognitiveMessage")
        if self.max_tokens is not None and (
            isinstance(self.max_tokens, bool)
            or not isinstance(self.max_tokens, int)
            or self.max_tokens <= 0
        ):
            raise ValueError("max_tokens must be a positive integer or None")
        _require_finite_number(
            self.temperature, "temperature must be a finite non-negative number"
        )
        if self.temperature < 0:
            raise ValueError("temperature must be a finite non-negative number")
        _require_mapping(self.extra_parameters, "extra_parameters must be a mapping")
        if any(not isinstance(stop, str) for stop in self.stop_sequences):
            raise TypeError("stop_sequences must contain strings")
        object.__setattr__(self, "extra_parameters", _freeze(self.extra_parameters))


@dataclass(frozen=True)
class CognitiveResponse:
    """Provider-independent cognitive completion response."""

    content: str
    finish_reason: str | None = None
    usage: CognitiveUsage = field(default_factory=CognitiveUsage)
    raw_metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_instance(self.content, str, "content must be a string")
        if self.finish_reason is not None:
            _require_instance(self.finish_reason, str, "finish_reason must be a string or None")
        _require_instance(self.usage, CognitiveUsage, "usage must be CognitiveUsage")
        _require_mapping(self.raw_metadata, "raw_metadata must be a mapping")
        object.__setattr__(self, "raw_metadata", _freeze(self.raw_metadata))


@runtime_checkable
class CognitiveProvider(Protocol):
    """Protocol defining the boundary between ELLE and replaceable LLM backends."""

    async def complete(self, request: CognitiveRequest) -> CognitiveResponse:
        """Execute a cognitive completion request asynchronously."""
        ...

    def provider_id(self) -> str:
        """Return a unique identifier for the underlying cognitive provider."""
        ...
