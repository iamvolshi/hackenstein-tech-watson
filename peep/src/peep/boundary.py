from __future__ import annotations

import base64
from dataclasses import dataclass

COMMAND_START_PREFIX = "__PEEP_COMMAND_START__:"
COMMAND_END_PREFIX = "__PEEP_COMMAND_END__:"


@dataclass(frozen=True, slots=True)
class CommandStartBoundary:
    command_id: str


@dataclass(frozen=True, slots=True)
class CommandEndBoundary:
    command_id: str
    exit_code: int


def _encode_command_id(command_id: str) -> str:
    if not command_id:
        raise ValueError("command_id must not be empty")
    encoded = base64.urlsafe_b64encode(command_id.encode("utf-8"))
    token = encoded.decode("ascii")
    return token.rstrip("=")


def _decode_command_id(token: str) -> str:
    if not token:
        raise ValueError("invalid command boundary")
    padding = "=" * (-len(token) % 4)
    padded = token + padding
    try:
        decoded_bytes = base64.urlsafe_b64decode(padded)
        command_id = decoded_bytes.decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        raise ValueError("invalid command boundary") from None
    if not command_id:
        raise ValueError("invalid command boundary")
    return command_id


def encode_command_start(command_id: str) -> str:
    return f"{COMMAND_START_PREFIX}{_encode_command_id(command_id)}"


def encode_command_end_prefix(command_id: str) -> str:
    return f"{COMMAND_END_PREFIX}{_encode_command_id(command_id)}"


def encode_command_end(command_id: str, exit_code: int) -> str:
    return f"{encode_command_end_prefix(command_id)}:{exit_code}"


def decode_command_start(line: str) -> CommandStartBoundary | None:
    stripped = _strip_line_ending(line)
    if not stripped.startswith(COMMAND_START_PREFIX):
        return None
    token = stripped[len(COMMAND_START_PREFIX) :]
    return CommandStartBoundary(command_id=_decode_command_id(token))


def decode_command_end(line: str) -> CommandEndBoundary | None:
    stripped = _strip_line_ending(line)
    if not stripped.startswith(COMMAND_END_PREFIX):
        return None
    remainder = stripped[len(COMMAND_END_PREFIX) :]
    token, sep, exit_code_text = remainder.rpartition(":")
    if not sep:
        raise ValueError("invalid command boundary")
    command_id = _decode_command_id(token)
    if not exit_code_text or exit_code_text != exit_code_text.strip():
        raise ValueError("invalid command boundary")
    try:
        exit_code = int(exit_code_text)
    except ValueError:
        raise ValueError("invalid command boundary") from None
    return CommandEndBoundary(command_id=command_id, exit_code=exit_code)


def _strip_line_ending(line: str) -> str:
    if line.endswith("\n"):
        line = line[:-1]
    if line.endswith("\r"):
        line = line[:-1]
    return line


__all__ = [
    "COMMAND_START_PREFIX",
    "COMMAND_END_PREFIX",
    "CommandStartBoundary",
    "CommandEndBoundary",
    "encode_command_start",
    "encode_command_end_prefix",
    "encode_command_end",
    "decode_command_start",
    "decode_command_end",
]
