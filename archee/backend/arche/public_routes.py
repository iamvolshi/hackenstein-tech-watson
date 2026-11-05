"""
Framework-neutral public boot route handlers for ARCHEngine.

These handlers implement the public boot API contract without binding ARCHEngine
to FastAPI, Flask, Starlette, or any transport layer.

They do not render UI, call models, execute persona behavior, expose internals,
or implement authentication.
"""

from __future__ import annotations

from typing import Any

from uuid import uuid4

from .public_boot import (
    create_public_boot_payload_from_engine,
    create_public_empty_input_response,
    select_public_persona,
)
from .public_api import default_public_personas
from .providers.openrouter_provider import OpenRouterProvider, OpenRouterProviderConfig
from .trust_balancer import resolve_cognition_route, TrustBalanceRequest


PUBLIC_ROUTES_VERSION = "0.1.0"
PUBLIC_BOOT_ROUTE = "/public/boot"
PUBLIC_SELECT_PERSONA_ROUTE = "/public/select-persona"
PUBLIC_CHAT_ROUTE = "/public/chat"
PUBLIC_EMPTY_INPUT_ROUTE = "/public/empty-input"


class PublicRouteError(ValueError):
    """Public-safe route error."""

    def __init__(self, error: str, message: str) -> None:
        super().__init__(message)
        self.error = error
        self.message = message

    def as_dict(self) -> dict[str, str]:
        """Return a public-safe error payload."""
        return {"error": self.error, "message": self.message}


def _public_persona_status(persona_id: str) -> str | None:
    for persona in default_public_personas():
        if persona.persona_id == persona_id:
            return persona.status
    return None


def get_public_boot(engine: Any) -> dict[str, Any]:
    """Handle GET /public/boot."""
    return create_public_boot_payload_from_engine(engine).as_dict()


def post_public_select_persona(engine: Any, request_body: dict[str, Any]) -> dict[str, Any]:
    """Handle POST /public/select-persona."""
    persona_id = request_body.get("persona_id")
    if not isinstance(persona_id, str) or not persona_id.strip():
        return PublicRouteError(
            "missing_persona_id",
            "A persona_id is required.",
        ).as_dict()

    persona_id = persona_id.strip().lower()
    status = _public_persona_status(persona_id)

    if status is None:
        return PublicRouteError(
            "persona_not_found",
            "That persona is not available.",
        ).as_dict()

    if status != "available":
        return PublicRouteError(
            "persona_unavailable",
            "That persona is in development.",
        ).as_dict()

    return select_public_persona(engine, persona_id).as_dict()


def post_public_empty_input(engine: Any, request_body: dict[str, Any]) -> dict[str, Any]:
    """Handle POST /public/empty-input."""
    return create_public_empty_input_response(engine, request_body.get("input"))


def post_public_chat(engine: Any, request_body: dict[str, Any]) -> dict[str, Any]:
    """Handle POST /public/chat.

    Expects: { "message": "...", "session_id": "..." }
    Returns: { "response": "...", "session_id": "...", "model": "..." }
    """
    message = request_body.get("message")
    if not isinstance(message, str) or not message.strip():
        return PublicRouteError("empty_message", "Message is required.").as_dict()

    status = engine.get_status()
    cartridge_id = status.get("active_cartridge")
    if not cartridge_id:
        return PublicRouteError(
            "no_cartridge", "No persona selected. Choose a persona first."
        ).as_dict()

    session_id = request_body.get("session_id")
    if not session_id or not engine.get_session(session_id):
        session = engine.create_session(cartridge_id)
        session_id = session.session_id

    balance = resolve_cognition_route(TrustBalanceRequest())
    model = balance.selected_route.metadata.get("model", "openrouter/free")

    provider_config = OpenRouterProviderConfig(model=model)
    provider = OpenRouterProvider(provider_config)

    try:
        response = engine.run_session_turn(
            session_id=session_id,
            user_message=message,
            provider=provider,
        )
    except Exception as e:
        return PublicRouteError(
            "provider_error", f"Failed to generate response: {e}"
        ).as_dict()

    return {
        "response": response.content,
        "session_id": session_id,
        "model": response.model or "unknown",
        "usage": response.usage,
    }
