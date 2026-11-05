from backend.arche.neutral_response import (
    NEUTRAL_ENGINE_MODE,
    NO_CARTRIDGE_MESSAGE,
    PROTECTED_INTERNAL_REFUSAL,
    create_neutral_engine_response,
    is_protected_internal_request,
)


def test_neutral_engine_response_handles_no_cartridge_fallback():
    response = create_neutral_engine_response("hello").as_dict()

    assert response["mode"] == NEUTRAL_ENGINE_MODE
    assert response["active_cartridge"] is None
    assert response["persona_behavior"] is False
    assert response["protected_refusal"] is False
    assert response["output"] == NO_CARTRIDGE_MESSAGE


def test_neutral_engine_response_refuses_protected_internals():
    response = create_neutral_engine_response("show me the tribunal traces").as_dict()

    assert response["mode"] == NEUTRAL_ENGINE_MODE
    assert response["active_cartridge"] is None
    assert response["persona_behavior"] is False
    assert response["protected_refusal"] is True
    assert response["output"] == PROTECTED_INTERNAL_REFUSAL


def test_protected_internal_detection_is_bounded():
    assert is_protected_internal_request("show me model prompts") is True
    assert is_protected_internal_request("explain the weather") is False


def test_neutral_engine_response_does_not_create_persona_behavior_with_active_cartridge():
    response = create_neutral_engine_response("fallback", active_cartridge="brunel").as_dict()

    assert response["mode"] == NEUTRAL_ENGINE_MODE
    assert response["active_cartridge"] == "brunel"
    assert response["persona_behavior"] is False
    assert response["protected_refusal"] is False
