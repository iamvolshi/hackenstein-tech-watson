"""Learning pathways for ELLE: fast-path directives and slow-path developmental progression."""

from elle.learning.epistemic_trigger import EpistemicTriggerPolicy
from elle.learning.fast_path import (
    AuthoritativeInstruction,
    create_authoritative_bill,
    enact_authoritative_bill,
    enact_authoritative_rule,
)
from elle.learning.slow_path import SlowPathCoordinator, SlowPathProgressionResult

__all__ = [
    "AuthoritativeInstruction",
    "EpistemicTriggerPolicy",
    "create_authoritative_bill",
    "enact_authoritative_bill",
    "enact_authoritative_rule",
    "SlowPathCoordinator",
    "SlowPathProgressionResult",
]
