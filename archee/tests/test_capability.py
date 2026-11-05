from backend.arche.capability import (
    CapabilityKind,
    CapabilityResolutionStatus,
    CapabilityStatus,
    create_capability,
    create_capability_layer,
    create_capability_request,
)


def test_capability_layer_registers_capabilities_without_granting_permission():
    layer = create_capability_layer(metadata={"mode": "inert"})
    capability = create_capability(
        "calculator",
        kind=CapabilityKind.TOOL,
        status=CapabilityStatus.REQUIRES_PERMISSION,
    )

    layer.register(capability)

    assert layer.metadata == {"mode": "inert"}
    assert layer.capabilities["calculator"] is capability


def test_capability_request_preserves_subject_payload_and_metadata():
    request = create_capability_request(
        "recall",
        "find relevant memory",
        actor="behavior",
        purpose="surface context",
        proposed_payload={"query": "prior doctrine"},
        metadata={"source": "test"},
    )

    assert request.capability_name == "recall"
    assert request.subject == "find relevant memory"
    assert request.actor == "behavior"
    assert request.purpose == "surface context"
    assert request.proposed_payload == {"query": "prior doctrine"}
    assert request.metadata == {"source": "test"}


def test_unknown_capability_resolution_is_unknown_not_executed():
    layer = create_capability_layer()
    request = create_capability_request("missing", "try missing thing")
    layer.request(request)

    resolution = layer.resolve(request)

    assert layer.requests == [request]
    assert resolution.status == CapabilityResolutionStatus.UNKNOWN_CAPABILITY
    assert resolution.reason == "unknown capability"
    assert resolution.capability is None


def test_unavailable_capability_resolution_is_recorded():
    layer = create_capability_layer()
    capability = create_capability(
        "local-model",
        kind=CapabilityKind.LOCAL_MODEL,
        status=CapabilityStatus.UNAVAILABLE,
    )
    request = create_capability_request("local-model", "route cognition")

    layer.register(capability)
    resolution = layer.resolve(request)

    assert resolution.status == CapabilityResolutionStatus.UNAVAILABLE
    assert resolution.capability is capability
    assert resolution.reason == "capability unavailable"


def test_permission_required_capability_resolution_defers_to_security_surface():
    layer = create_capability_layer()
    capability = create_capability(
        "shell",
        kind=CapabilityKind.SHELL,
        status=CapabilityStatus.REQUIRES_PERMISSION,
        adapter="mcp",
    )
    request = create_capability_request("shell", "inspect workspace")

    layer.register(capability)
    resolution = layer.resolve(request)

    assert resolution.status == CapabilityResolutionStatus.REQUIRES_PERMISSION
    assert resolution.capability is capability
    assert resolution.reason == "capability requires permission review"


def test_available_capability_resolves_without_authorizing_execution():
    layer = create_capability_layer()
    capability = create_capability(
        "recall-surface",
        kind=CapabilityKind.RECALL_SURFACE,
        status=CapabilityStatus.AVAILABLE,
    )
    request = create_capability_request("recall-surface", "retrieve context")

    layer.register(capability)
    resolution = layer.resolve(request)

    assert resolution.status == CapabilityResolutionStatus.RESOLVED
    assert resolution.capability is capability
    assert resolution.reason == "capability available"


def test_capability_records_are_serializable():
    layer = create_capability_layer(metadata={"owner": "capability"})
    capability = create_capability(
        "workspace",
        kind=CapabilityKind.WORKSPACE_SURFACE,
        description="workspace attention surface",
        status=CapabilityStatus.AVAILABLE,
        metadata={"side_effects": False},
    )
    request = create_capability_request(
        "workspace",
        "focus paper",
        proposed_payload={"paper_id": "paper-1"},
    )

    layer.register(capability)
    layer.request(request)
    resolution = layer.resolve(request)

    assert capability.as_dict()["name"] == "workspace"
    assert request.as_dict()["proposed_payload"] == {"paper_id": "paper-1"}
    assert resolution.as_dict()["capability"]["name"] == "workspace"
    assert layer.as_dict()["capability_count"] == 1
    assert layer.as_dict()["request_count"] == 1
    assert layer.as_dict()["resolution_count"] == 1
