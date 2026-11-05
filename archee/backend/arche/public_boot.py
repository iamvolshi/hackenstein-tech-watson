"""
Public boot integration helpers for ARCHEngine.

These helpers connect safe runtime status to public boot payloads. They do not
serve HTTP, render UI, call models, execute persona behavior, or expose private
runtime internals.
"""

from __future__ import annotations

from typing import Any

from .neutral_response import create_neutral_engine_response
from .public_api import PublicBootPayload, create_public_boot_payload


PUBLIC_BOOT_VERSION = "0.1.0"


def _active_cartridge_from_engine(engine: Any) -> str | None:
    """Return the active cartridge id from an engine-like object."""
    status = engine.get_status()
    return status.get("active_cartridge")


def create_public_boot_payload_from_engine(engine: Any) -> PublicBootPayload:
    """Create a public boot payload from sanitized engine status."""
    return create_public_boot_payload(
        active_cartridge=_active_cartridge_from_engine(engine),
    )


def select_public_persona(engine: Any, persona_id: str) -> PublicBootPayload:
    """Load a cartridge identity and return the updated public boot payload."""
    engine.load_cartridge(persona_id)
    return create_public_boot_payload_from_engine(engine)


def create_public_empty_input_response(engine: Any, raw_input: Any = None) -> dict[str, Any]:
    """Return a safe neutral fallback response for empty public input."""
    return create_neutral_engine_response(
        raw_input,
        active_cartridge=_active_cartridge_from_engine(engine),
    ).as_dict()
