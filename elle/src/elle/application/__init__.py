"""Deterministic consumers of stored developmental knowledge.

Applying is selecting, not executing: ELLE returns which rules govern an
operational context; the host decides what to do with them. No cognition,
no provider, no I/O beyond the injected store.
"""

from elle.application.rule_application import RuleApplicationService

__all__ = ["RuleApplicationService"]
