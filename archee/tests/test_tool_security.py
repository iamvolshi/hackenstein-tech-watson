from backend.arche.tool_security import (
    ToolPermissionStatus,
    ToolRiskLevel,
    create_tool_capability,
    create_tool_request,
    create_tool_security_surface,
)


def test_tool_security_registers_capabilities():
    surface = create_tool_security_surface()
    capability = create_tool_capability(
        "shell",
        risk_level=ToolRiskLevel.MEDIUM,
    )

    surface.register(capability)

    assert surface.capabilities["shell"] is capability


def test_unknown_capabilities_are_blocked():
    surface = create_tool_security_surface()
    request = create_tool_request("unknown", "user")

    check = surface.check(request)

    assert check.status == ToolPermissionStatus.BLOCKED


def test_high_risk_capabilities_require_review():
    surface = create_tool_security_surface()
    surface.register(
        create_tool_capability(
            "filesystem",
            risk_level=ToolRiskLevel.HIGH,
        )
    )

    check = surface.check(
        create_tool_request("filesystem", "user")
    )

    assert check.status == ToolPermissionStatus.REQUIRES_REVIEW


def test_allowed_capabilities_pass_checks():
    surface = create_tool_security_surface()
    surface.register(
        create_tool_capability(
            "calculator",
            risk_level=ToolRiskLevel.LOW,
        )
    )

    check = surface.check(
        create_tool_request("calculator", "user")
    )

    assert check.status == ToolPermissionStatus.ALLOWED
