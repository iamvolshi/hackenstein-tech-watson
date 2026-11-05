from backend.arche.adapter import (
    AdapterKind,
    AdapterResultStatus,
    AdapterStatus,
    create_adapter,
    create_adapter_request,
    create_adapter_surface,
)
from backend.arche.capability import (
    CapabilityKind,
    CapabilityStatus,
    create_capability,
    create_capability_request,
)


def test_adapter_surface_registers_adapters_without_execution():
    surface = create_adapter_surface(metadata={"mode": "translation"})
    adapter = create_adapter(
        "mcp",
        kind=AdapterKind.MCP,
        status=AdapterStatus.AVAILABLE,
    )

    surface.register(adapter)

    assert surface.metadata == {"mode": "translation"}
    assert surface.adapters["mcp"] is adapter


def test_adapter_request_preserves_capability_context_and_payload():
    capability = create_capability(
        "shell",
        kind=CapabilityKind.SHELL,
        status=CapabilityStatus.REQUIRES_PERMISSION,
    )
    capability_request = create_capability_request(
        "shell",
        "inspect repo",
        proposed_payload={"command": "ls"},
    )

    request = create_adapter_request(
        "shell-adapter",
        "translate shell request",
        capability=capability,
        capability_request=capability_request,
        proposed_payload={"command": "ls"},
        metadata={"source": "test"},
    )

    assert request.adapter_name == "shell-adapter"
    assert request.subject == "translate shell request"
    assert request.capability is capability
    assert request.capability_request is capability_request
    assert request.proposed_payload == {"command": "ls"}
    assert request.metadata == {"source": "test"}


def test_unknown_adapter_result_is_recorded_not_executed():
    surface = create_adapter_surface()
    request = create_adapter_request("missing", "translate missing thing")
    surface.request(request)

    result = surface.translate(request)

    assert surface.requests == [request]
    assert result.status == AdapterResultStatus.UNKNOWN_ADAPTER
    assert result.reason == "unknown adapter"
    assert result.translated_payload == {}


def test_unavailable_adapter_result_is_recorded():
    surface = create_adapter_surface()
    adapter = create_adapter(
        "local-model",
        kind=AdapterKind.LOCAL_MODEL,
        status=AdapterStatus.UNAVAILABLE,
    )
    request = create_adapter_request("local-model", "translate model call")

    surface.register(adapter)
    result = surface.translate(request)

    assert result.status == AdapterResultStatus.UNAVAILABLE
    assert result.reason == "adapter unavailable"
    assert result.translated_payload == {}


def test_adapter_rejects_unsupported_capability_kind():
    surface = create_adapter_surface()
    adapter = create_adapter(
        "workspace-adapter",
        kind=AdapterKind.WORKSPACE,
        status=AdapterStatus.AVAILABLE,
        supported_capability_kinds=[CapabilityKind.WORKSPACE_SURFACE.value],
    )
    capability = create_capability(
        "shell",
        kind=CapabilityKind.SHELL,
        status=CapabilityStatus.REQUIRES_PERMISSION,
    )
    request = create_adapter_request(
        "workspace-adapter",
        "wrong boundary",
        capability=capability,
    )

    surface.register(adapter)
    result = surface.translate(request)

    assert result.status == AdapterResultStatus.UNSUPPORTED
    assert result.reason == "capability kind not supported by adapter"


def test_available_adapter_translates_payload_without_performing_it():
    surface = create_adapter_surface()
    adapter = create_adapter(
        "mcp",
        kind=AdapterKind.MCP,
        status=AdapterStatus.AVAILABLE,
        supported_capability_kinds=[CapabilityKind.MCP_RESOURCE.value],
    )
    capability = create_capability(
        "repo-resource",
        kind=CapabilityKind.MCP_RESOURCE,
        status=CapabilityStatus.REQUIRES_PERMISSION,
    )
    request = create_adapter_request(
        "mcp",
        "translate repo resource",
        capability=capability,
        proposed_payload={"resource": "repo", "operation": "fetch"},
    )

    surface.register(adapter)
    result = surface.translate(request)

    assert result.status == AdapterResultStatus.TRANSLATED
    assert result.reason == "adapter translation recorded"
    assert result.translated_payload == {
        "adapter": "mcp",
        "kind": "mcp",
        "subject": "translate repo resource",
        "payload": {"resource": "repo", "operation": "fetch"},
    }


def test_adapter_records_are_serializable():
    surface = create_adapter_surface(metadata={"owner": "adapter"})
    adapter = create_adapter(
        "archive",
        kind=AdapterKind.ARCHIVE,
        description="archive translation boundary",
        status=AdapterStatus.AVAILABLE,
        metadata={"side_effects": False},
    )
    request = create_adapter_request(
        "archive",
        "translate archive write",
        proposed_payload={"record_id": "record-1"},
    )

    surface.register(adapter)
    surface.request(request)
    result = surface.translate(request)

    assert adapter.as_dict()["name"] == "archive"
    assert request.as_dict()["proposed_payload"] == {"record_id": "record-1"}
    assert result.as_dict()["translated_payload"]["adapter"] == "archive"
    assert surface.as_dict()["adapter_count"] == 1
    assert surface.as_dict()["request_count"] == 1
    assert surface.as_dict()["result_count"] == 1
