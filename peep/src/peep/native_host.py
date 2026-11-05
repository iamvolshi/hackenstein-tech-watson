from __future__ import annotations

import json
import os
import struct
import sys
from collections.abc import Callable
from typing import BinaryIO

from peep.api import run_builder_contract
from peep.bridge import serialize_builder_result
from peep.result import BuilderResult

MAX_NATIVE_MESSAGE_BYTES = 2_000_000

_REQUEST_KEYS = frozenset({"builder", "contract"})

__all__ = [
    "MAX_NATIVE_MESSAGE_BYTES",
    "NativeMessagingError",
    "encode_native_message",
    "read_native_message",
    "write_native_message",
    "execute_native_request",
    "serve_native_host",
    "run_native_host",
]


class NativeMessagingError(ValueError):
    pass


def encode_native_message(payload: dict[str, object]) -> bytes:
    body = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(body) > MAX_NATIVE_MESSAGE_BYTES:
        raise NativeMessagingError(
            "native messaging message exceeds 2,000,000 bytes"
        )
    return struct.pack("=I", len(body)) + body


def read_native_message(stream: BinaryIO) -> dict[str, object] | None:
    header = stream.read(4)
    if not header:
        return None
    if len(header) != 4:
        raise NativeMessagingError(
            "truncated native messaging length prefix"
        )
    (length,) = struct.unpack("=I", header)
    if length > MAX_NATIVE_MESSAGE_BYTES:
        raise NativeMessagingError(
            "native messaging message exceeds 2,000,000 bytes"
        )
    body = stream.read(length)
    if len(body) != length:
        raise NativeMessagingError("truncated native messaging message")
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        raise NativeMessagingError(
            "native messaging message must be valid JSON"
        ) from None
    if not isinstance(parsed, dict):
        raise NativeMessagingError(
            "native messaging message must be a JSON object"
        )
    return parsed


def write_native_message(stream: BinaryIO, payload: dict[str, object]) -> None:
    encoded = encode_native_message(payload)
    written = stream.write(encoded)
    if written != len(encoded):
        raise NativeMessagingError("failed to write native messaging message")
    stream.flush()


def execute_native_request(
    message: dict[str, object],
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> dict[str, object]:
    if set(message.keys()) != _REQUEST_KEYS:
        return {"error": "request must contain exactly builder and contract"}
    builder_name = message["builder"]
    contract = message["contract"]
    if not isinstance(builder_name, str) or not isinstance(contract, str):
        return {"error": "builder and contract must be strings"}
    try:
        result = runner(builder_name, contract)
    except ValueError as exc:
        return {"error": str(exc)}
    except RuntimeError as exc:
        return {"error": str(exc)}
    except Exception:
        return {"error": "builder execution failed"}
    return serialize_builder_result(result)


def serve_native_host(
    reader: BinaryIO,
    writer: BinaryIO,
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> int:
    while True:
        try:
            message = read_native_message(reader)
        except ValueError:
            return 1
        if message is None:
            return 0
        response = execute_native_request(message, runner)
        try:
            write_native_message(writer, response)
        except ValueError:
            return 1


def run_native_host(
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> int:
    if os.name == "nt":
        import msvcrt

        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    return serve_native_host(
        sys.stdin.buffer,
        sys.stdout.buffer,
        runner,
    )
