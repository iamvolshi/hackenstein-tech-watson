"""Smoke tests for Quartermaster resource posture decisions."""

from backend.arche import (
    QuartermasterRequest,
    ResourceBudget,
    create_quartermaster_trace,
    decide_resource_posture,
)
from backend.arche.quartermaster import DEFAULT_FREE_MODEL


def test_quartermaster_defaults_to_free_first():
    request = QuartermasterRequest(category="conversation", mode_id="000")

    decision = decide_resource_posture(request)

    assert decision.request_id == request.request_id
    assert decision.category == "conversation"
    assert decision.resource_posture == "free_first"
    assert decision.preferred_model == DEFAULT_FREE_MODEL
    assert decision.fallback_models == [DEFAULT_FREE_MODEL]
    assert decision.paid_allowed is False
    assert decision.admin_override_applied is False
    assert "minimum sufficient intelligence" in decision.reason


def test_quartermaster_accepts_admin_override():
    request = QuartermasterRequest(
        category="technical",
        mode_id="711",
        is_admin=True,
        admin_override_model="openrouter/admin-model",
    )

    decision = decide_resource_posture(request)

    assert decision.resource_posture == "admin_override"
    assert decision.preferred_model == "openrouter/admin-model"
    assert decision.paid_allowed is True
    assert decision.admin_override_applied is True
    assert decision.trust_constraints()["admin_model"] == "openrouter/admin-model"


def test_quartermaster_allows_emergency_escalation_when_budget_allows():
    request = QuartermasterRequest(category="sentinel", mode_id="911", urgency_weight=1.0)
    budget = ResourceBudget(emergency_paid_allowed=True, daily_spend_limit_usd=10.0)

    decision = decide_resource_posture(request, budget)

    assert decision.resource_posture == "emergency_escalation_allowed"
    assert decision.paid_allowed is True
    assert decision.preferred_model == DEFAULT_FREE_MODEL


def test_quartermaster_blocks_paid_escalation_when_daily_spend_limit_reached():
    request = QuartermasterRequest(
        category="research",
        mode_id="611",
        consequence_weight=0.95,
    )
    budget = ResourceBudget(
        paid_allowed=True,
        daily_spend_limit_usd=1.0,
        current_daily_spend_usd=1.0,
    )

    decision = decide_resource_posture(request, budget)

    assert decision.resource_posture == "free_first"
    assert decision.paid_allowed is False
    assert any("Daily spend limit reached" in note for note in decision.metadata["notes"])


def test_create_quartermaster_trace_contains_request_budget_and_decision():
    request = QuartermasterRequest(category="fast", mode_id="000")
    budget = ResourceBudget()

    trace = create_quartermaster_trace(request, budget)

    assert trace.request.request_id == request.request_id
    assert trace.budget.policy == budget.policy
    assert trace.decision.request_id == request.request_id
    assert trace.metadata["quartermaster_version"]
