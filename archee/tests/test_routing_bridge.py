from backend.arche import (
    DEFAULT_FREE_MODEL,
    FreemapChoice,
    QuartermasterDecision,
    QuartermasterRequest,
    ROUTING_BRIDGE_VERSION,
    RoutingBridgeTrace,
    create_quartermaster_trace,
    load_freemap_choice,
    policy_from_freemap,
    route_with_quartermaster,
)


def test_freemap_choice_is_serializable_record():
    choice = FreemapChoice(
        category="research",
        primary="openrouter/free",
        fallback=["openrouter/free"],
        avoid=["expensive-model"],
        source="test",
        metadata={"scope": "unit"},
    )

    assert choice.as_dict()["category"] == "research"
    assert choice.as_dict()["avoid"] == ["expensive-model"]


def test_routing_bridge_trace_public_dict_redacts_model_choice():
    trace = RoutingBridgeTrace(
        freemap=FreemapChoice(
            primary="private-model",
            fallback=["private-fallback"],
            avoid=["blocked-model"],
        )
    )

    public = trace.public_dict()

    assert public["freemap"]["primary"] == "admin_selected"
    assert public["freemap"]["fallback"] == ["admin_selected"]
    assert public["freemap"]["avoid"] == []


def test_policy_from_freemap_uses_freemap_when_no_admin_override():
    choice = FreemapChoice(
        category="conversation",
        primary="openrouter/free",
        fallback=["openrouter/free"],
        source="test",
    )
    decision = QuartermasterDecision(
        category="conversation",
        preferred_model="ignored-admin-model",
        fallback_models=[DEFAULT_FREE_MODEL],
        paid_allowed=False,
        admin_override_applied=False,
        resource_posture="free_first",
    )

    policy = policy_from_freemap(choice, decision)

    assert policy.default_binding.model == "openrouter/free"
    assert policy.default_binding.metadata["routing_intent"] == "freemap:conversation"
    assert policy.allow_user_model_override is False
    assert policy.reveal_model_to_public is False


def test_policy_from_freemap_honors_admin_override():
    choice = FreemapChoice(primary="openrouter/free")
    decision = QuartermasterDecision(
        category="conversation",
        preferred_model="admin-model",
        fallback_models=[DEFAULT_FREE_MODEL],
        paid_allowed=True,
        admin_override_applied=True,
        resource_posture="admin_override",
    )

    policy = policy_from_freemap(choice, decision)

    assert policy.default_binding.model == "admin-model"
    assert policy.default_binding.metadata["routing_intent"] == "admin_override"
    assert policy.default_binding.route_type == "remote_escalation_allowed"


def test_route_with_quartermaster_returns_trace_without_model_call():
    request = QuartermasterRequest(
        request_id="req-1",
        packet_id="packet-1",
        state_id="steady",
        mode_id="conversation",
        category="conversation",
    )

    trace = route_with_quartermaster(request)

    assert trace.request_id == "req-1"
    assert trace.quartermaster.request_id == "req-1"
    assert trace.freemap.category == "conversation"
    assert trace.trust.request_id == "req-1"
    assert trace.metadata == {"routing_bridge_version": ROUTING_BRIDGE_VERSION}
    assert len(trace.notes) == 3
