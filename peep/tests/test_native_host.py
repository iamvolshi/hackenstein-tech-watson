from __future__ import annotations

import io
import json
import struct
import sys
from collections.abc import Callable

import pytest

import peep
import peep.native_host as native_host_module
from peep.native_host import (
    MAX_NATIVE_MESSAGE_BYTES,
    NativeMessagingError,
    encode_native_message,
    execute_native_request,
    read_native_message,
    run_native_host,
    serve_native_host,
    write_native_message,
)
from peep.result import BuilderResult


def _fake_result(
    *,
    completed: bool = False,
    blocked: bool = False,
    exit_code: int = 0,
    report: str = "",
) -> BuilderResult:
    return BuilderResult(
        exit_code=exit_code,
        completed=completed,
        blocked=blocked,
        report=report,
    )


def _runner_ok(builder_name: str, contract: str) -> BuilderResult:
    return _fake_result()


def _spy_runner() -> tuple[Callable[[str, str], BuilderResult], list[tuple[str, str]]]:
    calls: list[tuple[str, str]] = []

    def runner(builder_name: str, contract: str) -> BuilderResult:
        calls.append((builder_name, contract))
        return _fake_result(
            completed=True,
            blocked=False,
            exit_code=0,
            report=f"PEEP-OCME-044 complete.\n{contract}",
        )

    return runner, calls


def _encode(payload: dict[str, object]) -> bytes:
    return encode_native_message(payload)


def _raw_encode(payload: dict[str, object]) -> bytes:
    body = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return struct.pack("=I", len(body)) + body


# ---------------------------------------------------------------------------
# Constants and module surface
# ---------------------------------------------------------------------------


def test_native_message_limit_exact() -> None:
    assert MAX_NATIVE_MESSAGE_BYTES == 2_000_000


def test_module_all_exact() -> None:
    assert native_host_module.__all__ == [
        "MAX_NATIVE_MESSAGE_BYTES",
        "NativeMessagingError",
        "encode_native_message",
        "read_native_message",
        "write_native_message",
        "execute_native_request",
        "serve_native_host",
        "run_native_host",
    ]


def test_package_exports_canonical_native_host_objects() -> None:
    assert peep.MAX_NATIVE_MESSAGE_BYTES is native_host_module.MAX_NATIVE_MESSAGE_BYTES
    assert peep.NativeMessagingError is native_host_module.NativeMessagingError
    assert peep.encode_native_message is native_host_module.encode_native_message
    assert peep.read_native_message is native_host_module.read_native_message
    assert peep.write_native_message is native_host_module.write_native_message
    assert peep.execute_native_request is native_host_module.execute_native_request
    assert peep.serve_native_host is native_host_module.serve_native_host
    assert peep.run_native_host is native_host_module.run_native_host


# ---------------------------------------------------------------------------
# Message framing
# ---------------------------------------------------------------------------


def test_encode_uses_standard_length_prefix() -> None:
    payload = {"builder": "opencode", "contract": "# build"}
    encoded = _encode(payload)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert len(encoded) == 4 + len(body)
    (length,) = struct.unpack("=I", encoded[:4])
    assert length == len(encoded) - 4
    assert encoded[4:] == body


def test_encode_matches_raw_protocol() -> None:
    payload = {"builder": "opencode", "contract": "# build"}
    assert _encode(payload) == _raw_encode(payload)


def test_encode_oversized_message_raises() -> None:
    big = "x" * (MAX_NATIVE_MESSAGE_BYTES + 1)
    with pytest.raises(NativeMessagingError, match="exceeds 2,000,000 bytes"):
        encode_native_message({"builder": "opencode", "contract": big})


def test_encode_empty_contract_allowed() -> None:
    encoded = _encode({"builder": "opencode", "contract": ""})
    assert len(encoded) > 4


def test_read_message_returns_none_on_eof() -> None:
    assert read_native_message(io.BytesIO(b"")) is None


def test_read_message_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    stream = io.BytesIO(_encode({"builder": "opencode", "contract": "# build"}))
    assert read_native_message(stream) == {
        "builder": "opencode",
        "contract": "# build",
    }


def test_read_message_truncated_prefix_raises() -> None:
    stream = io.BytesIO(b"\x00\x00")
    with pytest.raises(NativeMessagingError, match="truncated native messaging length"):
        read_native_message(stream)


def test_read_message_truncated_body_raises() -> None:
    payload = {"builder": "opencode", "contract": "# build"}
    encoded = _encode(payload)
    stream = io.BytesIO(encoded[:-3])
    with pytest.raises(NativeMessagingError, match="truncated native messaging message"):
        read_native_message(stream)


def test_read_message_oversized_length_raises() -> None:
    header = struct.pack("=I", MAX_NATIVE_MESSAGE_BYTES + 1)
    stream = io.BytesIO(header)
    with pytest.raises(NativeMessagingError, match="exceeds 2,000,000 bytes"):
        read_native_message(stream)


def test_read_message_invalid_json_raises() -> None:
    body = b"{not json"
    stream = io.BytesIO(struct.pack("=I", len(body)) + body)
    with pytest.raises(NativeMessagingError, match="valid JSON"):
        read_native_message(stream)


def test_read_message_non_object_json_raises() -> None:
    body = b"[1, 2, 3]"
    stream = io.BytesIO(struct.pack("=I", len(body)) + body)
    with pytest.raises(NativeMessagingError, match="JSON object"):
        read_native_message(stream)


def test_read_message_utf8_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    stream = io.BytesIO(_encode({"builder": "opencode", "contract": "héllo"}))
    assert read_native_message(stream) == {"builder": "opencode", "contract": "héllo"}


def test_read_message_multiple_sequential(monkeypatch: pytest.MonkeyPatch) -> None:
    first = _encode({"builder": "opencode", "contract": "one"})
    second = _encode({"builder": "codex", "contract": "two"})
    stream = io.BytesIO(first + second)
    assert read_native_message(stream) == {"builder": "opencode", "contract": "one"}
    assert read_native_message(stream) == {"builder": "codex", "contract": "two"}
    assert read_native_message(stream) is None


def test_write_message_writes_frame_and_flushes() -> None:
    stream = io.BytesIO()
    write_native_message(stream, {"builder": "opencode", "contract": "# build"})
    assert stream.getvalue() == _encode({"builder": "opencode", "contract": "# build"})


def test_write_message_flushes() -> None:
    class _NoFlush(io.BytesIO):
        flushed = False

        def flush(self) -> None:
            self.flushed = True

    stream = _NoFlush()
    write_native_message(stream, {"builder": "opencode", "contract": "# build"})
    assert stream.flushed


# ---------------------------------------------------------------------------
# Request execution
# ---------------------------------------------------------------------------


def test_execute_ok_serializes_builder_result(monkeypatch: pytest.MonkeyPatch) -> None:
    runner, _ = _spy_runner()
    response = execute_native_request(
        {"builder": "opencode", "contract": "# build"},
        runner,
    )
    assert response == {
        "completed": True,
        "blocked": False,
        "exit_code": 0,
        "report": "PEEP-OCME-044 complete.\n# build",
    }


def test_execute_forwards_builder_and_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    runner, calls = _spy_runner()
    execute_native_request(
        {"builder": "codex", "contract": "# task"},
        runner,
    )
    assert calls == [("codex", "# task")]


def test_execute_extra_field_rejected() -> None:
    response = execute_native_request(
        {"builder": "opencode", "contract": "# build", "extra": 1},
        _runner_ok,
    )
    assert response == {"error": "request must contain exactly builder and contract"}


def test_execute_missing_field_rejected() -> None:
    response = execute_native_request({"builder": "opencode"}, _runner_ok)
    assert response == {"error": "request must contain exactly builder and contract"}


def test_execute_non_string_builder_rejected() -> None:
    response = execute_native_request(
        {"builder": 123, "contract": "# build"},
        _runner_ok,
    )
    assert response == {"error": "builder and contract must be strings"}


def test_execute_non_string_contract_rejected() -> None:
    response = execute_native_request(
        {"builder": "opencode", "contract": ["# build"]},
        _runner_ok,
    )
    assert response == {"error": "builder and contract must be strings"}


def test_execute_value_error_maps_to_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing(builder_name: str, contract: str) -> BuilderResult:
        raise ValueError("unknown builder")

    response = execute_native_request(
        {"builder": "nope", "contract": "# build"},
        failing,
    )
    assert response == {"error": "unknown builder"}


def test_execute_runtime_error_maps_to_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing(builder_name: str, contract: str) -> BuilderResult:
        raise RuntimeError("builder not installed")

    response = execute_native_request(
        {"builder": "opencode", "contract": "# build"},
        failing,
    )
    assert response == {"error": "builder not installed"}


def test_execute_unexpected_error_maps_to_generic(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing(builder_name: str, contract: str) -> BuilderResult:
        raise OSError("boom")

    response = execute_native_request(
        {"builder": "opencode", "contract": "# build"},
        failing,
    )
    assert response == {"error": "builder execution failed"}


def test_execute_never_raises_for_runner_failures() -> None:
    def failing(builder_name: str, contract: str) -> BuilderResult:
        raise AssertionError("unexpected")

    response = execute_native_request(
        {"builder": "opencode", "contract": "# build"},
        failing,
    )
    assert response == {"error": "builder execution failed"}


# ---------------------------------------------------------------------------
# Serve loop
# ---------------------------------------------------------------------------


def _serve_reader(*messages: dict[str, object]) -> io.BytesIO:
    return io.BytesIO(b"".join(_encode(message) for message in messages))


def test_serve_empty_input_returns_zero() -> None:
    writer = io.BytesIO()
    assert serve_native_host(_serve_reader(), writer, _runner_ok) == 0
    assert writer.getvalue() == b""


def test_serve_single_request_writes_response() -> None:
    writer = io.BytesIO()
    runner, _ = _spy_runner()
    code = serve_native_host(
        _serve_reader({"builder": "opencode", "contract": "# build"}),
        writer,
        runner,
    )
    assert code == 0
    messages = []
    stream = io.BytesIO(writer.getvalue())
    while (message := read_native_message(stream)) is not None:
        messages.append(message)
    assert messages == [
        {
            "completed": True,
            "blocked": False,
            "exit_code": 0,
            "report": "PEEP-OCME-044 complete.\n# build",
        }
    ]


def test_serve_multiple_requests_writes_all_responses() -> None:
    writer = io.BytesIO()
    runner, _ = _spy_runner()
    code = serve_native_host(
        _serve_reader(
            {"builder": "opencode", "contract": "one"},
            {"builder": "codex", "contract": "two"},
        ),
        writer,
        runner,
    )
    assert code == 0
    stream = io.BytesIO(writer.getvalue())
    messages = []
    while (message := read_native_message(stream)) is not None:
        messages.append(message)
    assert len(messages) == 2
    assert all(message["completed"] is True for message in messages)
    assert messages[0]["report"] == "PEEP-OCME-044 complete.\none"
    assert messages[1]["report"] == "PEEP-OCME-044 complete.\ntwo"


def test_serve_malformed_request_writes_error_response() -> None:
    writer = io.BytesIO()
    code = serve_native_host(
        _serve_reader({"builder": "opencode"}),
        writer,
        _runner_ok,
    )
    assert code == 0
    stream = io.BytesIO(writer.getvalue())
    assert read_native_message(stream) == {
        "error": "request must contain exactly builder and contract"
    }


def test_serve_malformed_frame_returns_one() -> None:
    writer = io.BytesIO()
    stream = io.BytesIO(b"\x00\x00")
    assert serve_native_host(stream, writer, _runner_ok) == 1
    assert writer.getvalue() == b""


def test_serve_writer_failure_returns_one() -> None:
    class _FailingWriter:
        def write(self, data: bytes) -> int:
            return 0

        def flush(self) -> None:
            return None

    assert serve_native_host(
        _serve_reader({"builder": "opencode", "contract": "# build"}),
        _FailingWriter(),
        _runner_ok,
    ) == 1


# ---------------------------------------------------------------------------
# run_native_host entrypoint
# ---------------------------------------------------------------------------


def test_run_native_host_uses_buffered_stdio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FakeStdin:
        def __init__(self) -> None:
            self.buffer = _serve_reader(
                {"builder": "opencode", "contract": "# build"}
            )

        def fileno(self) -> int:
            return 1

    class _FakeStdout:
        def __init__(self) -> None:
            self.buffer = io.BytesIO()

        def fileno(self) -> int:
            return 2

    stdin = _FakeStdin()
    stdout = _FakeStdout()
    monkeypatch.setattr("peep.native_host.os.name", "posix")
    monkeypatch.setattr("peep.native_host.sys.stdin", stdin)
    monkeypatch.setattr("peep.native_host.sys.stdout", stdout)
    runner, _ = _spy_runner()
    assert run_native_host(runner) == 0
    stream = io.BytesIO(stdout.buffer.getvalue())
    assert read_native_message(stream) is not None


def test_run_native_host_windows_sets_binary_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_modes: list[tuple[int, int]] = []

    class _FakeMsvcrt:
        @staticmethod
        def setmode(fd: int, mode: int) -> int:
            set_modes.append((fd, mode))
            return 0

    class _FakeStdin:
        def __init__(self) -> None:
            self.buffer = _serve_reader()

        def fileno(self) -> int:
            return 1

    class _FakeStdout:
        def __init__(self) -> None:
            self.buffer = io.BytesIO()

        def fileno(self) -> int:
            return 2

    monkeypatch.setattr("peep.native_host.os.name", "nt")
    monkeypatch.setitem(sys.modules, "msvcrt", _FakeMsvcrt)
    monkeypatch.setattr("peep.native_host.sys.stdin", _FakeStdin())
    monkeypatch.setattr("peep.native_host.sys.stdout", _FakeStdout())
    assert run_native_host(_runner_ok) == 0
    assert len(set_modes) == 2


def test_run_native_host_posix_skips_binary_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[str] = []

    class _FakeStdin:
        def __init__(self) -> None:
            self.buffer = _serve_reader()

    class _FakeStdout:
        def __init__(self) -> None:
            self.buffer = io.BytesIO()

    monkeypatch.setattr("peep.native_host.os.name", "posix")
    monkeypatch.setattr("peep.native_host.sys.stdin", _FakeStdin())
    monkeypatch.setattr("peep.native_host.sys.stdout", _FakeStdout())

    def fake_serve(reader, writer, runner) -> int:
        called.append("serve")
        return 7

    monkeypatch.setattr("peep.native_host.serve_native_host", fake_serve)
    assert run_native_host(_runner_ok) == 7
    assert called == ["serve"]


# ---------------------------------------------------------------------------
# Canonical full-flow simulation
# ---------------------------------------------------------------------------


def test_native_host_end_to_end_framing(monkeypatch: pytest.MonkeyPatch) -> None:
    incoming = _encode({"builder": "opencode", "contract": "# build"})
    writer = io.BytesIO()
    runner, _ = _spy_runner()
    assert serve_native_host(io.BytesIO(incoming), writer, runner) == 0
    stream = io.BytesIO(writer.getvalue())
    response = read_native_message(stream)
    assert response is not None
    assert response["completed"] is True
    assert read_native_message(stream) is None


def test_native_host_message_is_utf8_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    incoming = _encode({"builder": "opencode", "contract": "héllo wörld"})
    writer = io.BytesIO()
    runner, _ = _spy_runner()
    serve_native_host(io.BytesIO(incoming), writer, runner)
    stream = io.BytesIO(writer.getvalue())
    response = read_native_message(stream)
    assert response is not None
    assert response["report"] == "PEEP-OCME-044 complete.\nhéllo wörld"


def test_native_host_error_payload_is_frameable() -> None:
    writer = io.BytesIO()
    serve_native_host(
        _serve_reader({"builder": "opencode"}),
        writer,
        _runner_ok,
    )
    stream = io.BytesIO(writer.getvalue())
    response = read_native_message(stream)
    assert response is not None
    assert "error" in response
