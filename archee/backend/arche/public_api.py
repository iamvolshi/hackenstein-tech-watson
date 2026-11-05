"""
Public API boundary primitives for ARCHEngine.

This module defines what may safely leave the private engine boundary for
frontend/API consumers.

Frontend access must be deliberate, sanitized, and narrow. Engine internals stay
server-side.

These objects are structural only. They do not create routes, enforce auth,
serve HTTP, or expose private runtime traces.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from .manifest import ARCHITECTURE_REVISION


PUBLIC_API_BOUNDARY_VERSION = "0.1.0"

PUBLIC_ENGINE_NAME = "ARCHEngine"
PUBLIC_ENGINE_STATUS = "private_engine_online"

PUBLIC_ALLOWED_FIELDS = (
    "engine_name",
    "architecture_revision",
    "public_status",
    "active_cartridge",
    "requires_persona_selection",
    "chat_enabled",
    "available_personas",
    "message",
)

NEVER_EXPOSE_FIELDS = (
    "full_manifest",
    "constitution_internals",
    "municipal_code_internals",
    "tribunal_traces",
    "pressure_traces",
    "whisperer_traces",
    "myth_residue",
    "seed_records",
    "archive_snapshots",
    "trust_routing",
    "model_prompts",
    "cartridge_internals",
    "private_docs",
    "admin_guts",
)


@dataclass(slots=True)
class PublicPersonaSummary:
    """Frontend-safe persona availability summary."""

    persona_id: str
    name: str
    status: str = "locked"
    public_label: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable public persona summary."""
        return asdict(self)


@dataclass(slots=True)
class PublicEngineStatus:
    """Sanitized engine status allowed to leave the private boundary."""

    engine_name: str = PUBLIC_ENGINE_NAME
    architecture_revision: str = ARCHITECTURE_REVISION
    public_status: str = PUBLIC_ENGINE_STATUS
    available_personas: list[PublicPersonaSummary] = field(default_factory=list)
    message: str = "ARCHEngine is private. Public clients receive sanitized status only."
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a frontend-safe public engine status snapshot."""
        return asdict(self)


@dataclass(slots=True)
class PublicBootPayload:
    """Sanitized boot payload for frontend persona selection."""

    engine_name: str = PUBLIC_ENGINE_NAME
    architecture_revision: str = ARCHITECTURE_REVISION
    public_status: str = PUBLIC_ENGINE_STATUS
    active_cartridge: str | None = None
    requires_persona_selection: bool = True
    chat_enabled: bool = False
    available_personas: list[PublicPersonaSummary] = field(default_factory=list)
    message: str = "ARCHEngine is online. Choose a persona to begin."
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a frontend-safe public boot payload."""
        return asdict(self)


def default_public_personas() -> list[PublicPersonaSummary]:
    """Return public-safe persona availability labels in boot-screen order."""
    return [
        PublicPersonaSummary(
            "brunel",
            "BRUNEL",
            "available",
            "Steady reasoning companion",
        ),
        PublicPersonaSummary(
            "psyrene",
            "PSYRENE",
            "in_dev",
            "Expressive emotional companion",
        ),
        PublicPersonaSummary(
            "galbud",
            "GALBUD",
            "in_dev",
            "Friendly everyday companion",
        ),
        PublicPersonaSummary(
            "chimera",
            "CHIMERA",
            "available",
            "Create a new persona",
        ),
    ]


def create_public_engine_status() -> PublicEngineStatus:
    """Create a sanitized public engine status snapshot."""
    return PublicEngineStatus(available_personas=default_public_personas())


def create_public_boot_payload(
    *,
    active_cartridge: str | None = None,
    available_personas: list[PublicPersonaSummary] | None = None,
) -> PublicBootPayload:
    """Create a sanitized public boot payload for persona selection."""
    requires_persona_selection = active_cartridge is None
    return PublicBootPayload(
        active_cartridge=active_cartridge,
        requires_persona_selection=requires_persona_selection,
        chat_enabled=not requires_persona_selection,
        available_personas=available_personas or default_public_personas(),
        message=(
            "ARCHEngine is online. Choose a persona to begin."
            if requires_persona_selection
            else "Persona cartridge loaded. Chat is available."
        ),
    )


def assert_public_payload_safe(payload: dict[str, Any]) -> bool:
    """Return True if a payload contains only public-allowed top-level fields."""
    return set(payload).issubset(set(PUBLIC_ALLOWED_FIELDS) | {"created_ts"})
