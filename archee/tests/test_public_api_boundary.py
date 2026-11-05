"""Smoke tests for the public API boundary."""

from backend.arche import (
    PUBLIC_ALLOWED_FIELDS,
    assert_public_payload_safe,
    create_public_engine_status,
)


def test_public_engine_status_is_safe():
    status = create_public_engine_status()
    payload = status.as_dict()

    assert assert_public_payload_safe(payload) is True
    assert set(payload).issubset(set(PUBLIC_ALLOWED_FIELDS) | {"created_ts"})
    assert payload["engine_name"] == "ARCHEngine"
    assert payload["available_personas"][0]["persona_id"] == "brunel"


def test_public_payload_rejects_unknown_top_level_key():
    payload = create_public_engine_status().as_dict()
    payload["internal_debug"] = {"not": "public"}

    assert assert_public_payload_safe(payload) is False
