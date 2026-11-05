from backend.arche import create_public_boot_payload
from backend.arche.public_api import assert_public_payload_safe


def test_public_boot_payload_requires_persona_selection_when_empty():
    payload = create_public_boot_payload().as_dict()

    assert payload["engine_name"] == "ARCHEngine"
    assert payload["active_cartridge"] is None
    assert payload["requires_persona_selection"] is True
    assert payload["chat_enabled"] is False
    assert payload["available_personas"]
    assert any(persona["persona_id"] == "brunel" for persona in payload["available_personas"])
    assert assert_public_payload_safe(payload) is True


def test_public_boot_persona_order_descriptors_and_statuses():
    payload = create_public_boot_payload().as_dict()
    personas = payload["available_personas"]

    assert [persona["persona_id"] for persona in personas] == [
        "brunel",
        "psyrene",
        "galbud",
        "chimera",
    ]
    assert [persona["status"] for persona in personas] == [
        "available",
        "in_dev",
        "in_dev",
        "in_dev",
    ]
    assert [persona["public_label"] for persona in personas] == [
        "Steady reasoning companion",
        "Expressive emotional companion",
        "Friendly everyday companion",
        "Create a new persona",
    ]


def test_public_boot_payload_enables_chat_when_cartridge_active():
    payload = create_public_boot_payload(active_cartridge="brunel").as_dict()

    assert payload["active_cartridge"] == "brunel"
    assert payload["requires_persona_selection"] is False
    assert payload["chat_enabled"] is True
    assert assert_public_payload_safe(payload) is True


def test_public_boot_payload_does_not_expose_forbidden_internal_fields():
    payload = create_public_boot_payload().as_dict()

    forbidden_fields = {
        "full_manifest",
        "constitution_internals",
        "municipal_code_internals",
        "tribunal_traces",
        "pressure_traces",
        "whisperer_traces",
        "model_prompts",
        "cartridge_internals",
        "admin_guts",
    }

    assert forbidden_fields.isdisjoint(set(payload))
