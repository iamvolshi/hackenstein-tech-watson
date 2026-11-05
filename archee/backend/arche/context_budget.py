"""
Context budget primitives for ARCHEngine.

Context budget describes capacity pressure, not luxury preference.
A free model can be affordable and still be the wrong tool when the work needs
more input context, output room, splitting, or orchestration than it can supply.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


CONTEXT_BUDGET_VERSION = "0.1.0"


@dataclass(slots=True)
class ContextBudget:
    """Token and context capacity requirements for a turn or working unit.

    Resource posture answers what the system should spend.
    Context budget answers what the work physically needs.
    """

    input_tokens_needed: int = 0
    output_tokens_needed: int = 0
    context_window_required: int = 0
    output_tokens_cap: int | None = None
    compression_allowed: bool = True
    split_allowed: bool = True
    multi_call_allowed: bool = False
    paid_context_allowed: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable context budget snapshot."""
        return asdict(self)

    @property
    def input_capacity_constrained(self) -> bool:
        """Whether requested input exceeds the stated context window."""
        if self.context_window_required <= 0:
            return False
        return self.input_tokens_needed > self.context_window_required

    @property
    def output_capacity_constrained(self) -> bool:
        """Whether requested output exceeds the stated output cap."""
        if self.output_tokens_cap is None:
            return False
        return self.output_tokens_needed > self.output_tokens_cap

    @property
    def capacity_constrained(self) -> bool:
        """Whether the budget indicates a context or output capacity limit."""
        return self.input_capacity_constrained or self.output_capacity_constrained


def create_context_budget(
    *,
    input_tokens_needed: int = 0,
    output_tokens_needed: int = 0,
    context_window_required: int = 0,
    output_tokens_cap: int | None = None,
    compression_allowed: bool = True,
    split_allowed: bool = True,
    multi_call_allowed: bool = False,
    paid_context_allowed: bool = False,
    metadata: dict[str, Any] | None = None,
) -> ContextBudget:
    """Create a context budget without making a resource-posture decision."""
    return ContextBudget(
        input_tokens_needed=input_tokens_needed,
        output_tokens_needed=output_tokens_needed,
        context_window_required=context_window_required,
        output_tokens_cap=output_tokens_cap,
        compression_allowed=compression_allowed,
        split_allowed=split_allowed,
        multi_call_allowed=multi_call_allowed,
        paid_context_allowed=paid_context_allowed,
        metadata=dict(metadata or {}),
    )
