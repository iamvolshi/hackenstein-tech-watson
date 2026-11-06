"""The empty model sockets — wired in, left empty, on purpose.

Plain words: ELLE's CognitiveProvider and WATSON's LlmAnalyzer
are sockets today, with no model provider picked (Darren's
ruling 7: keep them as sockets, pick the model later). This
module holds those sockets open and says so honestly. No
provider is ever picked or imported here.

What actually runs instead is deterministic, with no model:
ELLE derives lessons through the engine loop, and Watson tells
an investigation through ``scribe.watson_adapter`` (its own
EvidenceAnalyzer, via Bun). Those paths do not go through here.
"""
from __future__ import annotations

REASON = (
    "no model provider picked — socket left empty, "
    "pick a model later (Darren's ruling 7)"
)


def elle_socket():
    """ELLE's model socket: empty. Returns None, with the reason in the status."""
    return None


def watson_socket():
    """WATSON's model socket: empty. Returns None, with the reason in the status."""
    return None


def status() -> dict:
    """The socket state: both providers None, sockets empty."""
    return {
        "elle_provider": None,
        "watson_provider": None,
        "sockets": "empty",
        "reason": REASON,
    }
