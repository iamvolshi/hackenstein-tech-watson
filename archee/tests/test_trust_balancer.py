from backend.arche import (
    DEFAULT_FREE_MODEL,
    TrustBalanceRequest,
    create_trust_balance_trace,
    default_admin_model_policy,
    resolve_cognition_route,
)


def test_default_route_uses_default_policy():
    request = TrustBalanceRequest()
    policy = default_admin_model_policy()

    decision = resolve_cognition_route(request, policy)

    assert decision.authorized is True
    assert decision.selected_route.metadata["model"] == DEFAULT_FREE_MODEL


def test_normal_users_cannot_override_models():
    request = TrustBalanceRequest(constraints={"user_requested_model": "secret-model"})

    decision = resolve_cognition_route(request, default_admin_model_policy())

    assert "ignored" in decision.metadata["notes"][0]


def test_create_trust_trace_returns_candidate_route():
    trace = create_trust_balance_trace()

    assert trace.decision.authorized is True
    assert len(trace.candidate_routes) == 1
    assert trace.candidate_routes[0].metadata["model"] == DEFAULT_FREE_MODEL
