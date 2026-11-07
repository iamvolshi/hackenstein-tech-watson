"""The model sockets — wired in, and now plugged into OpenRouter.

Plain words: ELLE's CognitiveProvider and WATSON's LlmAnalyzer
are sockets. Darren's ruling 7 said keep them as sockets and
pick the model later; later is now, and the pick is OpenRouter.
Different models for different parts of the system (Darren,
Nov 6): talk has its own model, ELLE has its own, Watson has
its own — each from its own env var (``OPENROUTER_MODEL_TALK``,
``OPENROUTER_MODEL_ELLE``, ``OPENROUTER_MODEL_WATSON``),
falling back to ``OPENROUTER_MODEL``, then to the default.
Talk's model is the fast conversational one; ELLE's is
super reasoning; Watson's tells in good prose — and every
default is a free or supercheap OpenRouter model (Darren,
Nov 6: run this on mostly free/supercheap models), each
part overridable by its own env var.

The sockets hand out a real OpenRouter provider when a key is
set in the environment (``OPENROUTER_API_KEY``), and stay empty
when it is not. The key is never read from a file, never
hard-coded, never logged.

What actually runs instead, when the sockets are empty, is
deterministic, with no model: ELLE derives lessons through
the engine loop, and Watson tells an investigation through
``scribe.watson_adapter`` (its own EvidenceAnalyzer, via
Bun). Those paths do not go through here. This module never
claims OpenRouter is live when the key is absent, and never
reports one shared model as if it covered every part.
"""
from __future__ import annotations

from .openrouter_provider import DEFAULT_MODEL, OpenRouterProvider, model_for, provider

REASON_EMPTY = "no OPENROUTER_API_KEY set — socket empty"

# Old name, kept so older callers keep their shape.
REASON = REASON_EMPTY


def elle_socket():
    """ELLE's model socket: OpenRouter with ELLE's model, else None."""
    return provider("elle")


def watson_socket():
    """WATSON's model socket: OpenRouter with Watson's model, else None."""
    return provider("watson")


def talk_socket():
    """Talk's model socket: OpenRouter with talk's model, else None."""
    return provider("talk")


def status() -> dict:
    """The socket state, one line per part, honest either way.

    Live: each provider is "openrouter:<its own model>",
    sockets "openrouter". Empty: all None, sockets "empty",
    reason says the key is missing. No part ever borrows
    another part's model in this report.
    """
    live = {part: provider(part) for part in ("talk", "elle", "watson")}
    if all(item is None for item in live.values()):
        return {
            "talk_provider": None,
            "elle_provider": None,
            "watson_provider": None,
            "sockets": "empty",
            "reason": REASON_EMPTY,
        }
    return {
        "talk_provider": (
            f"openrouter:{live['talk'].model}" if live["talk"] is not None else None
        ),
        "elle_provider": (
            f"openrouter:{live['elle'].model}" if live["elle"] is not None else None
        ),
        "watson_provider": (
            f"openrouter:{live['watson'].model}" if live["watson"] is not None else None
        ),
        "sockets": "openrouter",
        "reason": (
            "OpenRouter live — key from OPENROUTER_API_KEY, never stored; "
            "each part runs its own model"
        ),
    }


__all__ = [
    "DEFAULT_MODEL",
    "REASON_EMPTY",
    "OpenRouterProvider",
    "elle_socket",
    "model_for",
    "provider",
    "status",
    "talk_socket",
    "watson_socket",
]
