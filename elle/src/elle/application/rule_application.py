"""Rule application loop (OCME-007, Shape A).

Closes the acting loop (rule → behavior) without opening an execution
runtime: the service selects which stored rules govern an operational
context and returns them. The host applies them.

Routes exclusively through ``filter_applicable_rules`` so scope-isolation
semantics cannot drift from the domain. Deterministic and provider-free.
"""

from __future__ import annotations

from elle.domain.rule import Rule, filter_applicable_rules
from elle.domain.scope import RuleScope
from elle.persistence.boundary import DevelopmentalHistoryStore


class RuleApplicationService:
    """Deterministic selector of governing rules for an operational scope."""

    def __init__(self, store: DevelopmentalHistoryStore) -> None:
        if not isinstance(store, DevelopmentalHistoryStore):
            raise TypeError("store must be a DevelopmentalHistoryStore")
        self._store = store

    @property
    def store(self) -> DevelopmentalHistoryStore:
        return self._store

    def applicable_rules(self, operational_scope: RuleScope) -> tuple[Rule, ...]:
        """Return stored rules governing ``operational_scope``.

        Delegates to ``filter_applicable_rules``: Project rules never leak
        into Persona operations, foreign Project rules never cross project
        boundaries, and Persona rules may inform same-namespace Projects.
        """
        if not isinstance(operational_scope, RuleScope):
            raise TypeError("operational_scope must be a RuleScope")
        return filter_applicable_rules(
            self._store.get_rules(), operational_scope
        )

    def applicable_directives(self, operational_scope: RuleScope) -> tuple[str, ...]:
        """Return the governing directives as plain strings, same order."""
        return tuple(rule.directive for rule in self.applicable_rules(operational_scope))
