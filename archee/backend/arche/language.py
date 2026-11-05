"""
Language layer primitives for ARCHEngine.

The Language / Translator layer carries language, translation, modality, and
normalization metadata after Packet Broker and before Sniffers.

This layer does not interpret meaning, judge intent, route cognition, enforce
law, or execute behavior. It prepares language-bearing packets so detection and
judgment layers can operate with clearer context.

These objects are structural only. They do not translate, normalize, infer, or
execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .packet import EnginePacket


LANGUAGE_LAYER_VERSION = "0.1.0"

MODALITIES = (
    "text",
    "voice",
    "image",
    "sensor",
    "system",
    "multimodal",
)


@dataclass(slots=True)
class LanguageProfile:
    """Language and modality profile for an engine packet."""

    profile_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    modality: str = "text"
    detected_language: str | None = None
    target_language: str | None = None
    translated: bool = False
    normalized: bool = False
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable language profile."""
        return asdict(self)


@dataclass(slots=True)
class TranslatedContent:
    """Translated or normalized content container."""

    translation_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    original_content: Any = None
    normalized_content: Any = None
    translated_content: Any = None
    source_language: str | None = None
    target_language: str | None = None
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable translated content container."""
        return asdict(self)


@dataclass(slots=True)
class LanguageFrame:
    """Language layer handoff frame."""

    packet_id: str | None = None
    packet: EnginePacket | None = None
    profile: LanguageProfile = field(default_factory=LanguageProfile)
    content: TranslatedContent = field(default_factory=TranslatedContent)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable language frame."""
        return asdict(self)


@dataclass(slots=True)
class LanguageTrace:
    """Operator-visible Language layer trace."""

    packet_id: str | None = None
    frame: LanguageFrame = field(default_factory=LanguageFrame)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable language trace."""
        return asdict(self)
