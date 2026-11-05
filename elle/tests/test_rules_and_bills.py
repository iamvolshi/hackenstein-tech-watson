from elle.domain.ancestry import ProvenanceTrace
from elle.domain.bill import Bill
from elle.domain.rule import Rule, filter_applicable_rules, is_scope_compatible
from elle.domain.scope import RuleScope


def test_rule_creation_and_provenance_linkage() -> None:
    trace = ProvenanceTrace.create_root("observation_trigger", metadata={"source": "test_suite"})
    extended_trace = trace.extend("rule_synthesis", metadata={"confidence": 0.95})

    scope = RuleScope.project("project-alpha", namespace="engineering")
    rule = Rule.create(
        directive="Require review approval before merging PRs",
        scope=scope,
        provenance_trace=extended_trace,
        rationale="Prevents unverified changes in critical codebase",
        confidence=0.95,
        tags=["git", "review", "quality"],
        metadata={"author": "elle_agent"},
    )

    assert rule.id() is not None
    assert len(rule.id()) > 0
    assert rule.directive == "Require review approval before merging PRs"
    assert rule.scope == scope
    assert rule.rationale == "Prevents unverified changes in critical codebase"
    assert rule.confidence == 0.95
    assert "git" in rule.tags
    assert rule.metadata.get("author") == "elle_agent"

    ancestry_nodes = rule.get_ancestry_nodes()
    assert len(ancestry_nodes) == 2
    assert ancestry_nodes[0].node_type == "observation_trigger"
    assert ancestry_nodes[1].node_type == "rule_synthesis"
    assert rule.provenance_trace is not None
    assert rule.provenance_trace.verify_integrity() is True


def test_project_rule_does_not_contaminate_persona_context() -> None:
    project_scope = RuleScope.project("project-phoenix", namespace="default")
    persona_scope = RuleScope.persona("persona-architect", namespace="default")

    project_rule = Rule.create(
        directive="Enforce tab indentation of 4 spaces",
        scope=project_scope,
        rationale="Project style uniformity",
    )

    # Project rule must not be applicable to persona scope
    assert not project_rule.is_applicable_to(persona_scope)
    assert not is_scope_compatible(project_rule.scope, persona_scope)
    assert project_scope.is_isolated_from(persona_scope)
    assert not project_scope.permits_access(persona_scope)


def test_cross_project_isolation() -> None:
    project_a = RuleScope.project("project-a", namespace="default")
    project_b = RuleScope.project("project-b", namespace="default")

    rule_a = Rule.create(
        directive="Build artifacts must use release profile",
        scope=project_a,
    )

    assert rule_a.is_applicable_to(project_a)
    assert not rule_a.is_applicable_to(project_b)
    assert not is_scope_compatible(rule_a.scope, project_b)
    assert project_a.is_isolated_from(project_b)


def test_persona_rule_applicability_and_filtering() -> None:
    persona_scope = RuleScope.persona("persona-qa", namespace="default")
    other_persona_scope = RuleScope.persona("persona-dev", namespace="default")
    project_scope = RuleScope.project("project-a", namespace="default")

    persona_rule = Rule.create(
        directive="Prioritize edge case test generation",
        scope=persona_scope,
    )
    project_rule = Rule.create(
        directive="Enforce 100% build pass rate on main",
        scope=project_scope,
    )

    # Persona rules apply to their own persona scope and inform project
    # scopes in the same namespace, but never to a different persona.
    assert persona_rule.is_applicable_to(persona_scope) is True
    assert persona_rule.is_applicable_to(other_persona_scope) is False
    assert persona_rule.is_applicable_to(project_scope) is True

    rules = [persona_rule, project_rule]

    # A PERSONA operational scope admits only the matching persona rule.
    filtered_for_persona = filter_applicable_rules(rules, persona_scope)
    assert len(filtered_for_persona) == 1
    assert filtered_for_persona[0].id() == persona_rule.id()

    # A PROJECT operational scope admits the persona rule (namespace match)
    # and the project rule (same project), in original order.
    filtered_for_project = filter_applicable_rules(rules, project_scope)
    assert len(filtered_for_project) == 2
    assert filtered_for_project[0].id() == persona_rule.id()
    assert filtered_for_project[1].id() == project_rule.id()


def test_bill_creation_and_non_enacting_legislative_boundary() -> None:
    scope = RuleScope.project("project-core", namespace="default")
    trace = ProvenanceTrace.create_root("deliberation", metadata={"session": "s123"})

    originating_rule = Rule.create(
        directive="Deprecate insecure legacy protocol v1",
        scope=scope,
        provenance_trace=trace,
    )

    bill = Bill.create(
        title="Deprecation of Legacy Protocol v1 Proposition",
        proposition="Enact system-wide deprecation of protocol v1 in favor of v2.",
        scope=scope,
        rationale="Repeated security vulnerabilities observed with v1.",
        originating_rule_id=originating_rule.id(),
        originating_observation_ids=["obs-1", "obs-2"],
        provenance_trace=trace,
        metadata={"proposer": "ELLE_ENGINE"},
    )

    assert bill.id() is not None
    assert len(bill.id()) > 0
    assert bill.title == "Deprecation of Legacy Protocol v1 Proposition"
    assert bill.proposition == "Enact system-wide deprecation of protocol v1 in favor of v2."
    assert bill.scope == scope
    assert bill.originating_rule_id == originating_rule.id()
    assert bill.originating_observation_ids == ("obs-1", "obs-2")
    assert bill.provenance_trace is not None
    assert bill.provenance_trace.verify_integrity() is True
    assert bill.metadata.get("proposer") == "ELLE_ENGINE"

    # Legislative boundary guarantee: Bills remain propositions without autonomous enactment
    assert bill.is_law is False
