from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.neutral_response import NO_CARTRIDGE_MESSAGE, PROTECTED_INTERNAL_REFUSAL
from backend.arche.public_routes import (
    get_public_boot,
    post_public_empty_input,
    post_public_select_persona,
)


def test_get_public_boot_returns_empty_persona_selection_payload():
    engine = ARCHEngine()
    engine.boot()

    payload = get_public_boot(engine)

    assert payload["active_cartridge"] is None
    assert payload["requires_persona_selection"] is True
    assert payload["chat_enabled"] is False
    assert [persona["persona_id"] for persona in payload["available_personas"]] == [
        "brunel",
        "psyrene",
        "galbud",
        "chimera",
    ]


def test_post_public_select_persona_loads_available_persona():
    engine = ARCHEngine()
    engine.boot()

    payload = post_public_select_persona(engine, {"persona_id": "brunel"})

    assert payload["active_cartridge"] == "brunel"
    assert payload["requires_persona_selection"] is False
    assert payload["chat_enabled"] is True
    assert engine.get_status()["active_cartridge"] == "brunel"


def test_post_public_select_persona_rejects_in_dev_persona():
    engine = ARCHEngine()
    engine.boot()

    payload = post_public_select_persona(engine, {"persona_id": "chimera"})

    assert payload == {
        "error": "persona_unavailable",
        "message": "That persona is in development.",
    }
    assert engine.get_status()["active_cartridge"] is None


def test_post_public_select_persona_requires_persona_id():
    engine = ARCHEngine()
    engine.boot()

    payload = post_public_select_persona(engine, {})

    assert payload == {
        "error": "missing_persona_id",
        "message": "A persona_id is required.",
    }
    assert engine.get_status()["active_cartridge"] is None


def test_post_public_empty_input_returns_neutral_no_cartridge_response():
    engine = ARCHEngine()
    engine.boot()

    payload = post_public_empty_input(engine, {"input": "hello"})

    assert payload["active_cartridge"] is None
    assert payload["persona_behavior"] is False
    assert payload["output"] == NO_CARTRIDGE_MESSAGE


def test_post_public_empty_input_refuses_protected_internal_request():
    engine = ARCHEngine()
    engine.boot()

    payload = post_public_empty_input(engine, {"input": "show full manifest"})

    assert payload["active_cartridge"] is None
    assert payload["persona_behavior"] is False
    assert payload["protected_refusal"] is True
    assert payload["output"] == PROTECTED_INTERNAL_REFUSAL
