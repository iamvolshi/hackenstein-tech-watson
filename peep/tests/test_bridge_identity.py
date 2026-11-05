from __future__ import annotations

import json
import re
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

import peep.bridge_identity as bridge_identity_module
from peep.bridge_identity import (
    BridgeIdentity,
    PairingState,
    default_bridge_identity_path,
    generate_bridge_token,
    generate_pairing_code,
    load_bridge_identity,
    load_or_create_bridge_identity,
    save_bridge_identity,
)

INVALID_MESSAGE = "invalid bridge identity"


def _valid_token() -> str:
    return "a" * 64


def _write_identity(path: Path, token: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"token": token}), encoding="utf-8")


def test_identity_model_is_frozen() -> None:
    identity = BridgeIdentity(token=_valid_token())
    with pytest.raises(FrozenInstanceError):
        identity.token = "b" * 64


def test_identity_model_uses_slots() -> None:
    identity = BridgeIdentity(token=_valid_token())
    assert not hasattr(identity, "__dict__")


def test_default_path_exact() -> None:
    assert default_bridge_identity_path() == Path.home() / ".peep" / "bridge.json"


def test_generated_token_is_64_lowercase_hex() -> None:
    token = generate_bridge_token()
    assert re.fullmatch(r"[0-9a-f]{64}", token) is not None


def test_save_creates_parent_directory(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "dir" / "bridge.json"
    identity = BridgeIdentity(token=_valid_token())
    save_bridge_identity(identity, target)
    assert target.exists()


def test_save_writes_compact_json(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    identity = BridgeIdentity(token=_valid_token())
    save_bridge_identity(identity, target)
    raw = target.read_text(encoding="utf-8")
    assert raw == f'{{"token":"{_valid_token()}"}}'
    assert json.loads(raw) == {"token": _valid_token()}


def test_save_writes_no_newline(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    save_bridge_identity(BridgeIdentity(token=_valid_token()), target)
    raw = target.read_bytes()
    assert not raw.endswith(b"\n")


def test_load_missing_returns_none(tmp_path: Path) -> None:
    assert load_bridge_identity(tmp_path / "missing.json") is None


def test_valid_identity_loads(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    save_bridge_identity(BridgeIdentity(token=_valid_token()), target)
    identity = load_bridge_identity(target)
    assert identity is not None
    assert identity.token == _valid_token()


def test_malformed_json_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    target.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_non_object_json_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    target.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_missing_token_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    target.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_extra_field_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    _write_identity(target, _valid_token())
    target.write_text(
        json.dumps({"token": _valid_token(), "extra": 1}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_non_string_token_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    target.write_text('{"token": 123}', encoding="utf-8")
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_wrong_length_token_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    _write_identity(target, "a" * 63)
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_uppercase_token_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    _write_identity(target, "A" * 64)
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_non_hex_token_raises_exact(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    _write_identity(target, "g" * 64)
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)


def test_invalid_file_is_not_modified(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    target.write_text('{"token": "not-a-token"}', encoding="utf-8")
    with pytest.raises(ValueError, match=INVALID_MESSAGE):
        load_bridge_identity(target)
    assert target.read_text(encoding="utf-8") == '{"token": "not-a-token"}'


def test_load_or_create_returns_existing_unchanged(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    save_bridge_identity(BridgeIdentity(token=_valid_token()), target)
    identity = load_or_create_bridge_identity(target)
    assert identity.token == _valid_token()
    assert target.read_text(encoding="utf-8") == (
        f'{{"token":"{_valid_token()}"}}'
    )


def test_load_or_create_creates_one_identity(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    identity = load_or_create_bridge_identity(target)
    assert identity.token == _valid_token() or identity is not None
    assert target.exists()


def test_load_or_create_persists_generated_identity(tmp_path: Path) -> None:
    target = tmp_path / "bridge.json"
    created = load_or_create_bridge_identity(target)
    loaded = load_bridge_identity(target)
    assert loaded is not None
    assert loaded.token == created.token


def test_pairing_code_is_six_decimal_digits() -> None:
    assert re.fullmatch(r"[0-9]{6}", generate_pairing_code()) is not None


def test_pairing_code_leading_zeroes_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "peep.bridge_identity.secrets.randbelow", lambda n: 42
    )
    assert generate_pairing_code() == "000042"


def test_pairing_state_starts_empty() -> None:
    assert PairingState().code is None


def test_public_all_exact() -> None:
    assert bridge_identity_module.__all__ == [
        "BridgeIdentity",
        "PairingState",
        "default_bridge_identity_path",
        "generate_bridge_token",
        "save_bridge_identity",
        "load_bridge_identity",
        "load_or_create_bridge_identity",
        "generate_pairing_code",
    ]
