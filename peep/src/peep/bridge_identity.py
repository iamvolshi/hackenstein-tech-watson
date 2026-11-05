from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from pathlib import Path

_HEX_DIGITS = "0123456789abcdef"
_INVALID_IDENTITY_MESSAGE = "invalid bridge identity"


@dataclass(frozen=True, slots=True)
class BridgeIdentity:
    token: str


@dataclass(slots=True)
class PairingState:
    code: str | None = None


def default_bridge_identity_path() -> Path:
    return Path.home() / ".peep" / "bridge.json"


def generate_bridge_token() -> str:
    return secrets.token_hex(32)


def generate_pairing_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _validate_token(token: object) -> None:
    if (
        not isinstance(token, str)
        or len(token) != 64
        or any(character not in _HEX_DIGITS for character in token)
    ):
        raise ValueError(_INVALID_IDENTITY_MESSAGE)


def save_bridge_identity(
    identity: BridgeIdentity,
    path: Path | None = None,
) -> None:
    _validate_token(identity.token)
    target = path if path is not None else default_bridge_identity_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {"token": identity.token},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    target.write_text(payload, encoding="utf-8", newline="")


def load_bridge_identity(
    path: Path | None = None,
) -> BridgeIdentity | None:
    target = path if path is not None else default_bridge_identity_path()
    if not target.exists():
        return None
    try:
        raw = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ValueError(_INVALID_IDENTITY_MESSAGE) from None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError(_INVALID_IDENTITY_MESSAGE) from None
    if not isinstance(parsed, dict) or set(parsed.keys()) != {"token"}:
        raise ValueError(_INVALID_IDENTITY_MESSAGE)
    token = parsed["token"]
    if not isinstance(token, str):
        raise ValueError(_INVALID_IDENTITY_MESSAGE)
    _validate_token(token)
    return BridgeIdentity(token=token)


def load_or_create_bridge_identity(
    path: Path | None = None,
) -> BridgeIdentity:
    existing = load_bridge_identity(path)
    if existing is not None:
        return existing
    identity = BridgeIdentity(token=generate_bridge_token())
    save_bridge_identity(identity, path)
    return identity


__all__ = [
    "BridgeIdentity",
    "PairingState",
    "default_bridge_identity_path",
    "generate_bridge_token",
    "save_bridge_identity",
    "load_bridge_identity",
    "load_or_create_bridge_identity",
    "generate_pairing_code",
]
