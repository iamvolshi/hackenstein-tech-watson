"""Minimal engine-owned session context policy.

This module holds the smallest policy boundary for deciding how much recent
in-memory session context (prior recorded turns) request assembly should include.
It is engine machinery, not cartridge meaning: it only bounds prior-turn context
and never touches system prompt, sampling, cartridge selection, or provider
routing.

It is not the memory network, Chronos, summarization, or persistence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final


class SessionContextPolicyError(ValueError):
    """Raised when a session context policy or history window is malformed."""


# Sentinel marking an unspecified history_limit argument, so an explicitly passed
# ``None`` still fails validation (distinct from "argument not provided").
UNSET: Final = object()


def validate_history_limit(history_limit: int) -> None:
    """Validate a bounded prior-turn history window, failing safely."""
    if isinstance(history_limit, bool) or not isinstance(history_limit, int):
        raise SessionContextPolicyError("history_limit must be an integer")
    if history_limit < 0:
        raise SessionContextPolicyError("history_limit must be >= 0")


@dataclass(frozen=True, slots=True)
class SessionContextPolicy:
    """Bounded prior-turn context policy for request assembly.

    ``history_limit`` is the maximum number of recent recorded turns to include as
    context, defaulting to 0 (no prior context).
    """

    history_limit: int = 0

    def __post_init__(self) -> None:
        validate_history_limit(self.history_limit)


def resolve_history_limit(
    history_limit: Any = UNSET,
    context_policy: SessionContextPolicy | None = None,
    session_policy: SessionContextPolicy | None = None,
) -> int:
    """Resolve the effective history limit from explicit and default policies.

    Precedence, highest to lowest:

    1. an explicitly provided ``history_limit`` (request-time override)
    2. an explicit ``context_policy`` (request-time override)
    3. ``session_policy`` (the session's cartridge-derived default)
    4. the conservative default of 0

    An explicitly passed ``history_limit`` (including ``None``), an invalid value,
    or a non-policy ``context_policy`` / ``session_policy`` fail safely with
    SessionContextPolicyError.
    """
    if context_policy is not None and not isinstance(context_policy, SessionContextPolicy):
        raise SessionContextPolicyError(
            "context_policy must be a SessionContextPolicy if set"
        )
    if session_policy is not None and not isinstance(session_policy, SessionContextPolicy):
        raise SessionContextPolicyError(
            "session_policy must be a SessionContextPolicy if set"
        )
    if history_limit is not UNSET:
        validate_history_limit(history_limit)
        return history_limit
    if context_policy is not None:
        return context_policy.history_limit
    if session_policy is not None:
        return session_policy.history_limit
    return 0
