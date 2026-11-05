"""OCME-007 acceptance: service delegates to the domain function and leaks nothing."""

from __future__ import annotations

import pytest

from elle.application.rule_application import RuleApplicationService
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.rule import Rule, filter_applicable_rules
from elle.domain.scope import RuleScope
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


def _seeded_store() -> InMemoryDevelopmentalHistoryStore:
    store = InMemoryDevelopmentalHistoryStore()
    trace = ProvenanceTrace.create_root("test")
    proj_a = RuleScope.project("proj-a", namespace="ns")
    proj_b = RuleScope.project("proj-b", namespace="ns")
    persona = RuleScope.persona("persona-1", namespace="ns")
    store.append_rule(
        Rule.create(directive="project A rule", scope=proj_a, provenance_trace=trace)
    )
    store.append_rule(
        Rule.create(directive="project B rule", scope=proj_b, provenance_trace=trace)
    )
    store.append_rule(
        Rule.create(directive="persona rule", scope=persona, provenance_trace=trace)
    )
    return store


def test_delegates_to_domain_function() -> None:
    store = _seeded_store()
    service = RuleApplicationService(store)
    scope = RuleScope.project("proj-a", namespace="ns")
    assert service.applicable_rules(scope) == filter_applicable_rules(
        store.get_rules(), scope
    )


def test_cross_scope_leakage_is_impossible() -> None:
    store = _seeded_store()
    service = RuleApplicationService(store)
    # Persona operations see only their own persona rules.
    persona_rules = service.applicable_rules(RuleScope.persona("persona-1", namespace="ns"))
    assert [r.directive for r in persona_rules] == ["persona rule"]
    # Project A sees its own rule plus same-namespace persona rules, never B.
    proj_rules = service.applicable_rules(RuleScope.project("proj-a", namespace="ns"))
    assert {r.directive for r in proj_rules} == {"project A rule", "persona rule"}
    # Foreign namespace sees nothing.
    assert service.applicable_rules(RuleScope.project("proj-a", namespace="other")) == ()


def test_directives_mirror_rules_and_rejects_bad_inputs() -> None:
    service = RuleApplicationService(_seeded_store())
    scope = RuleScope.project("proj-b", namespace="ns")
    assert service.applicable_directives(scope) == tuple(
        r.directive for r in service.applicable_rules(scope)
    )
    with pytest.raises(TypeError):
        service.applicable_rules("nope")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        RuleApplicationService(object())  # type: ignore[arg-type]
