from __future__ import annotations

import io
import json
import re
import threading
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from http.server import HTTPServer

import pytest

import peep
import peep.bridge as bridge_module
from peep.bridge import (
    BRIDGE_HOST,
    DEFAULT_BRIDGE_PORT,
    MAX_REQUEST_BYTES,
    PAIRING_CODE_HEADER,
    TOKEN_HEADER,
    BridgeResponse,
    create_bridge_handler,
    create_bridge_server,
    encode_bridge_payload,
    execute_bridge_request,
    serialize_builder_result,
    serve_bridge,
)
from peep.bridge_identity import PairingState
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
        return _fake_result()

    return runner, calls


def _json_body(builder: str = "opencode", contract: str = "# build") -> bytes:
    return json.dumps({"builder": builder, "contract": contract}).encode("utf-8")


def _make_handler(
    *,
    token: str = "secret",
    runner: Callable[[str, str], BuilderResult] = _runner_ok,
    pairing_state: PairingState | None = None,
):
    return create_bridge_handler(
        token=token,
        runner=runner,
        pairing_state=(
            pairing_state if pairing_state is not None else PairingState()
        ),
    )


class _FakeBridgeServer:
    def __init__(self) -> None:
        self.served = 0
        self.closed = 0

    def serve_forever(self) -> None:
        self.served += 1

    def server_close(self) -> None:
        self.closed += 1


class _FakeConnection:
    def __init__(self, request: bytes) -> None:
        self.rfile = io.BytesIO(request)
        self.wfile = io.BytesIO()

    def makefile(self, mode: str, bufsize: int = 0) -> io.BytesIO:
        if "w" in mode:
            return self.wfile
        return self.rfile

    def sendall(self, data: bytes) -> None:
        self.wfile.write(data)


class _TrackingRfile(io.BytesIO):
    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.max_pos = 0

    def read(self, size: int = -1) -> bytes:
        data = super().read(size)
        self.max_pos = max(self.max_pos, self.tell())
        return data

    def readline(self, size: int = -1) -> bytes:
        data = super().readline(size)
        self.max_pos = max(self.max_pos, self.tell())
        return data


class _TrackingConnection:
    def __init__(self, request: bytes) -> None:
        self.rfile = _TrackingRfile(request)
        self.wfile = io.BytesIO()

    def makefile(self, mode: str, bufsize: int = 0) -> io.BytesIO:
        if "w" in mode:
            return self.wfile
        return self.rfile

    def sendall(self, data: bytes) -> None:
        self.wfile.write(data)


def _build_request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    pairing_code: str | None = None,
    body: bytes = b"",
    content_length: object | None = None,
) -> bytes:
    lines = [
        f"{method} {path} HTTP/1.1",
        "Host: 127.0.0.1",
        "Connection: close",
    ]
    if token is not None:
        lines.append(f"{TOKEN_HEADER}: {token}")
    if pairing_code is not None:
        lines.append(f"{PAIRING_CODE_HEADER}: {pairing_code}")
    if content_length is not None:
        lines.append(f"Content-Length: {content_length}")
    elif body:
        lines.append(f"Content-Length: {len(body)}")
    head = "\r\n".join(lines) + "\r\n\r\n"
    return head.encode("ascii") + body


def _parse_response(response: bytes) -> tuple[int, dict[str, str], bytes]:
    head, _, body = response.partition(b"\r\n\r\n")
    lines = head.decode("iso-8859-1").split("\r\n")
    status_code = int(lines[0].split(" ")[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            key, _, value = line.partition(":")
            headers[key.strip().lower()] = value.strip()
    return status_code, headers, body


def _run_handler(
    handler_type: type,
    request: bytes,
) -> tuple[int, dict[str, str], bytes]:
    connection = _FakeConnection(request)
    handler_type(connection, ("127.0.0.1", 45678), object())
    return _parse_response(connection.wfile.getvalue())


def test_bridge_host_exact() -> None:
    assert BRIDGE_HOST == "127.0.0.1"


def test_default_bridge_port_exact() -> None:
    assert DEFAULT_BRIDGE_PORT == 8765


def test_max_request_bytes_exact() -> None:
    assert MAX_REQUEST_BYTES == 2_000_000


def test_token_header_exact() -> None:
    assert TOKEN_HEADER == "X-PEEP-Token"


def test_bridge_response_frozen() -> None:
    response = BridgeResponse(status_code=200, payload={})
    with pytest.raises(FrozenInstanceError):
        response.status_code = 201


def test_bridge_response_uses_slots() -> None:
    response = BridgeResponse(status_code=200, payload={})
    assert not hasattr(response, "__dict__")


def test_serialize_builder_result_exact() -> None:
    result = _fake_result(completed=True, blocked=False, exit_code=0, report="r")
    assert serialize_builder_result(result) == {
        "completed": True,
        "blocked": False,
        "exit_code": 0,
        "report": "r",
    }


def test_serialize_preserves_report_unchanged() -> None:
    report = "line 1\nline 2\n  indented\n"
    result = _fake_result(report=report)
    assert serialize_builder_result(result)["report"] == report


def test_matching_token_accepted() -> None:
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token="secret",
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.status_code == 200


def test_missing_token_returns_401() -> None:
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token=None,
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.status_code == 401
    assert response.payload == {"error": "unauthorized"}


def test_wrong_token_returns_401() -> None:
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token="wrong",
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.status_code == 401
    assert response.payload == {"error": "unauthorized"}


def test_token_matching_case_sensitive() -> None:
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token="SECRET",
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.status_code == 401


def test_unauthorized_does_not_parse_json() -> None:
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token="wrong",
        body=b"\xff\xfe\xfd",
        runner=_runner_ok,
    )
    assert response.status_code == 401
    assert response.payload == {"error": "unauthorized"}


def test_unauthorized_does_not_invoke_runner() -> None:
    runner, calls = _spy_runner()
    response = execute_bridge_request(
        expected_token="secret",
        supplied_token="wrong",
        body=_json_body(),
        runner=runner,
    )
    assert response.status_code == 401
    assert calls == []


def test_invalid_utf8_returns_exact_400() -> None:
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=b"\xff\xfe\xfd",
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {"error": "request body must be valid UTF-8"}


def test_invalid_json_returns_exact_400() -> None:
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=b"{not json",
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {"error": "request body must be valid JSON"}


def test_non_object_json_returns_exact_400() -> None:
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=json.dumps([1, 2]).encode("utf-8"),
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {
        "error": "request must contain exactly builder and contract"
    }


def test_missing_builder_returns_exact_400() -> None:
    body = json.dumps({"contract": "c"}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {
        "error": "request must contain exactly builder and contract"
    }


def test_missing_contract_returns_exact_400() -> None:
    body = json.dumps({"builder": "b"}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {
        "error": "request must contain exactly builder and contract"
    }


def test_additional_field_returns_exact_400() -> None:
    body = json.dumps({"builder": "b", "contract": "c", "extra": 1}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {
        "error": "request must contain exactly builder and contract"
    }


def test_non_string_builder_returns_exact_400() -> None:
    body = json.dumps({"builder": 5, "contract": "c"}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {"error": "builder and contract must be strings"}


def test_non_string_contract_returns_exact_400() -> None:
    body = json.dumps({"builder": "b", "contract": {"a": 1}}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=_runner_ok,
    )
    assert response.status_code == 400
    assert response.payload == {"error": "builder and contract must be strings"}


def test_empty_contract_accepted() -> None:
    runner, calls = _spy_runner()
    body = json.dumps({"builder": "b", "contract": ""}).encode("utf-8")
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=body,
        runner=runner,
    )
    assert response.status_code == 200
    assert calls == [("b", "")]


def test_builder_string_passed_unchanged() -> None:
    runner, calls = _spy_runner()
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(builder="opencode", contract="c"),
        runner=runner,
    )
    assert response.status_code == 200
    assert calls == [("opencode", "c")]


def test_contract_string_passed_unchanged() -> None:
    runner, calls = _spy_runner()
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(contract="exact contract text"),
        runner=runner,
    )
    assert response.status_code == 200
    assert calls == [("opencode", "exact contract text")]


def test_unicode_contract_passed_unchanged() -> None:
    runner, calls = _spy_runner()
    contract = "\u00e9\u4e2d markdown\n"
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(contract=contract),
        runner=runner,
    )
    assert response.status_code == 200
    assert calls == [("opencode", contract)]


def test_multiline_contract_passed_unchanged() -> None:
    runner, calls = _spy_runner()
    contract = "line 1\n\nline 2\n  indented\n"
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(contract=contract),
        runner=runner,
    )
    assert response.status_code == 200
    assert calls == [("opencode", contract)]


def test_successful_result_returns_200() -> None:
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.status_code == 200


def test_complete_result_payload_exact() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        return _fake_result(completed=True, blocked=False, exit_code=0, report="r")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.payload == {
        "completed": True,
        "blocked": False,
        "exit_code": 0,
        "report": "r",
    }


def test_blocked_result_payload_exact() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        return _fake_result(completed=False, blocked=True, exit_code=1, report="r")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.payload == {
        "completed": False,
        "blocked": True,
        "exit_code": 1,
        "report": "r",
    }


def test_unknown_result_payload_exact() -> None:
    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=_runner_ok,
    )
    assert response.payload == {
        "completed": False,
        "blocked": False,
        "exit_code": 0,
        "report": "",
    }


def test_original_report_returned() -> None:
    report = "# PEEP-OCME-042\n\ncomplete.\n"

    def runner(builder_name: str, contract: str) -> BuilderResult:
        return _fake_result(report=report)

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.payload["report"] == report


def test_value_error_returns_400_exact() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        raise ValueError("unknown builder: nope")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.status_code == 400
    assert response.payload == {"error": "unknown builder: nope"}


def test_runtime_error_returns_409_exact() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        raise RuntimeError("builder not installed: opencode")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.status_code == 409
    assert response.payload == {"error": "builder not installed: opencode"}


def test_unexpected_exception_returns_canonical_500() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        raise OSError("boom")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.status_code == 500
    assert response.payload == {"error": "builder execution failed"}


def test_unexpected_exception_text_not_exposed() -> None:
    def runner(builder_name: str, contract: str) -> BuilderResult:
        raise OSError("boom")

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert "boom" not in json.dumps(response.payload)


def test_returned_builder_result_not_modified() -> None:
    result = _fake_result(completed=True, blocked=False, exit_code=2, report="r")

    def runner(builder_name: str, contract: str) -> BuilderResult:
        return result

    response = execute_bridge_request(
        expected_token="t",
        supplied_token="t",
        body=_json_body(),
        runner=runner,
    )
    assert response.status_code == 200
    assert result.completed is True
    assert result.exit_code == 2
    assert result.report == "r"


def test_payload_encoding_compact_json() -> None:
    assert encode_bridge_payload({"a": 1, "b": "x"}) == b'{"a":1,"b":"x"}'


def test_payload_encoding_utf8() -> None:
    encoded = encode_bridge_payload({"status": "ok"})
    encoded.decode("utf-8")


def test_payload_encoding_no_newline() -> None:
    encoded = encode_bridge_payload({"a": 1})
    assert not encoded.endswith(b"\n")


def test_unicode_report_preserved() -> None:
    report = "\u00e9\u4e2d\n"
    encoded = encode_bridge_payload({"report": report})
    decoded = json.loads(encoded.decode("utf-8"))
    assert decoded["report"] == report


def test_handler_empty_token_rejected() -> None:
    with pytest.raises(ValueError, match="bridge token must not be empty"):
        _make_handler(token="")


def test_handler_binds_supplied_runner() -> None:
    handler_type = _make_handler(token="t")
    assert handler_type.bridge_runner is _runner_ok
    assert handler_type.bridge_token == "t"


def test_server_binds_only_localhost() -> None:
    server = create_bridge_server(token="t", port=48123)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


def test_server_default_port_used() -> None:
    server = create_bridge_server(token="t")
    try:
        assert server.server_address[1] == DEFAULT_BRIDGE_PORT
    finally:
        server.server_close()


def test_server_explicit_port_used() -> None:
    server = create_bridge_server(token="t", port=48124)
    try:
        assert server.server_address[1] == 48124
    finally:
        server.server_close()


def test_server_invalid_low_port_rejected() -> None:
    with pytest.raises(ValueError, match="bridge port must be between 1 and 65535"):
        create_bridge_server(token="t", port=0)


def test_server_invalid_high_port_rejected() -> None:
    with pytest.raises(ValueError, match="bridge port must be between 1 and 65535"):
        create_bridge_server(token="t", port=65536)


def test_server_empty_token_rejected() -> None:
    with pytest.raises(ValueError, match="bridge token must not be empty"):
        create_bridge_server(token="")


def test_server_creation_no_serve_forever(monkeypatch) -> None:
    calls: list[object] = []

    def fake_serve_forever(self: object) -> None:
        calls.append(True)

    monkeypatch.setattr(HTTPServer, "serve_forever", fake_serve_forever)
    server = create_bridge_server(token="t", port=48125)
    try:
        assert calls == []
    finally:
        server.server_close()


def test_http_health_returns_200() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(handler_type, _build_request("GET", "/health"))
    assert status == 200


def test_http_health_payload_exact() -> None:
    handler_type = _make_handler()
    _, _, body = _run_handler(handler_type, _build_request("GET", "/health"))
    assert json.loads(body.decode("utf-8")) == {"status": "ok"}


def test_http_health_no_token_required() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(handler_type, _build_request("GET", "/health"))
    assert status == 200


def test_http_health_json_content_type() -> None:
    handler_type = _make_handler()
    _, headers, _ = _run_handler(handler_type, _build_request("GET", "/health"))
    assert headers["content-type"] == "application/json; charset=utf-8"


def test_http_health_no_cache() -> None:
    handler_type = _make_handler()
    _, headers, _ = _run_handler(handler_type, _build_request("GET", "/health"))
    assert headers["cache-control"] == "no-store"


def test_http_build_valid_returns_200() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", body=_json_body())
    status, _, body = _run_handler(handler_type, request)
    assert status == 200
    payload = json.loads(body.decode("utf-8"))
    assert payload == {
        "completed": False,
        "blocked": False,
        "exit_code": 0,
        "report": "",
    }


def test_http_build_missing_content_length_411() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret")
    status, _, body = _run_handler(handler_type, request)
    assert status == 411
    assert json.loads(body.decode("utf-8")) == {"error": "content length required"}


def test_http_build_invalid_content_length_400() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", content_length="abc")
    status, _, body = _run_handler(handler_type, request)
    assert status == 400
    assert json.loads(body.decode("utf-8")) == {"error": "invalid content length"}


def test_http_build_negative_content_length_400() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", content_length=-5)
    status, _, body = _run_handler(handler_type, request)
    assert status == 400
    assert json.loads(body.decode("utf-8")) == {"error": "invalid content length"}


def test_http_build_oversized_413() -> None:
    handler_type = _make_handler()
    request = _build_request(
        "POST", "/build", token="secret", content_length=MAX_REQUEST_BYTES + 1
    )
    status, _, body = _run_handler(handler_type, request)
    assert status == 413
    assert json.loads(body.decode("utf-8")) == {"error": "request body too large"}


def test_http_build_oversized_body_not_read() -> None:
    handler_type = _make_handler()
    request = _build_request(
        "POST", "/build", token="secret", content_length=MAX_REQUEST_BYTES + 1
    )
    connection = _TrackingConnection(request)
    handler_type(connection, ("127.0.0.1", 45678), object())
    header_end = request.index(b"\r\n\r\n") + 4
    assert connection.rfile.max_pos <= header_end


def test_http_build_reads_exact_declared_bytes() -> None:
    handler_type = _make_handler()
    body = _json_body()
    request = _build_request("POST", "/build", token="secret", body=body)
    connection = _TrackingConnection(request)
    handler_type(connection, ("127.0.0.1", 45678), object())
    header_end = request.index(b"\r\n\r\n") + 4
    assert connection.rfile.max_pos == header_end + len(body)


def test_http_build_token_header_forwarded() -> None:
    handler_type = _make_handler(token="tok-123")
    request = _build_request("POST", "/build", token="tok-123", body=_json_body())
    status, _, _ = _run_handler(handler_type, request)
    assert status == 200
    wrong_request = _build_request("POST", "/build", token="other", body=_json_body())
    wrong_status, _, _ = _run_handler(handler_type, wrong_request)
    assert wrong_status == 401


def test_http_build_response_content_length_exact() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", body=_json_body())
    _, headers, body = _run_handler(handler_type, request)
    assert int(headers["content-length"]) == len(body)


def test_http_build_response_nosniff() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", body=_json_body())
    _, headers, _ = _run_handler(handler_type, request)
    assert headers["x-content-type-options"] == "nosniff"


def test_http_build_no_wildcard_cors() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/build", token="secret", body=_json_body())
    _, headers, _ = _run_handler(handler_type, request)
    assert "access-control-allow-origin" not in headers


def test_http_options_build_204() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(handler_type, _build_request("OPTIONS", "/build"))
    assert status == 204


def test_http_options_build_empty_body() -> None:
    handler_type = _make_handler()
    _, _, body = _run_handler(handler_type, _build_request("OPTIONS", "/build"))
    assert body == b""


def test_http_options_allowed_methods_exact() -> None:
    handler_type = _make_handler()
    _, headers, _ = _run_handler(handler_type, _build_request("OPTIONS", "/build"))
    assert headers["access-control-allow-methods"] == "POST, OPTIONS"


def test_http_options_allow_headers_include_token() -> None:
    handler_type = _make_handler()
    _, headers, _ = _run_handler(handler_type, _build_request("OPTIONS", "/build"))
    assert headers["access-control-allow-headers"] == (
        "Content-Type, X-PEEP-Token, X-PEEP-Pairing-Code"
    )


def test_http_unknown_get_404() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(handler_type, _build_request("GET", "/nope"))
    assert status == 404


def test_http_unknown_post_404() -> None:
    handler_type = _make_handler()
    request = _build_request("POST", "/nope", token="secret", body=_json_body())
    status, _, _ = _run_handler(handler_type, request)
    assert status == 404


def test_http_unknown_options_404() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(handler_type, _build_request("OPTIONS", "/nope"))
    assert status == 404


def test_http_request_logging_silent(capsys) -> None:
    handler_type = _make_handler()
    _run_handler(handler_type, _build_request("GET", "/health"))
    _run_handler(
        handler_type,
        _build_request("POST", "/build", token="secret", body=_json_body()),
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_serve_bridge_calls_serve_forever(monkeypatch) -> None:
    server = _FakeBridgeServer()

    monkeypatch.setattr(
        "peep.bridge.create_bridge_server",
        lambda **kwargs: server,
    )
    serve_bridge(token="t")
    assert server.served == 1


def test_serve_bridge_closes_after_normal_return(monkeypatch) -> None:
    server = _FakeBridgeServer()

    monkeypatch.setattr(
        "peep.bridge.create_bridge_server",
        lambda **kwargs: server,
    )
    serve_bridge(token="t")
    assert server.closed == 1


def test_serve_bridge_closes_after_exception(monkeypatch) -> None:
    class _FailingServer:
        def __init__(self) -> None:
            self.closed = 0

        def serve_forever(self) -> None:
            raise RuntimeError("boom")

        def server_close(self) -> None:
            self.closed += 1

    server = _FailingServer()
    monkeypatch.setattr(
        "peep.bridge.create_bridge_server",
        lambda **kwargs: server,
    )
    with pytest.raises(RuntimeError):
        serve_bridge(token="t")
    assert server.closed == 1


def test_serve_bridge_creates_no_threads(monkeypatch) -> None:
    server = _FakeBridgeServer()
    monkeypatch.setattr(
        "peep.bridge.create_bridge_server",
        lambda **kwargs: server,
    )
    before = threading.active_count()
    serve_bridge(token="t")
    after = threading.active_count()
    assert after == before


def test_pairing_header_constant_exact() -> None:
    assert PAIRING_CODE_HEADER == "X-PEEP-Pairing-Code"


def test_pairing_handler_requires_non_empty_token() -> None:
    with pytest.raises(ValueError, match="bridge token must not be empty"):
        create_bridge_handler(token="", pairing_state=PairingState())


def test_pair_start_requires_permanent_token() -> None:
    handler_type = _make_handler()
    status, _, body = _run_handler(
        handler_type, _build_request("POST", "/pair/start")
    )
    assert status == 401
    assert json.loads(body.decode("utf-8")) == {"error": "unauthorized"}


def test_pair_start_missing_token_returns_401() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(
        handler_type, _build_request("POST", "/pair/start")
    )
    assert status == 401


def test_pair_start_wrong_token_returns_401() -> None:
    handler_type = _make_handler()
    status, _, body = _run_handler(
        handler_type,
        _build_request("POST", "/pair/start", token="wrong"),
    )
    assert status == 401
    assert json.loads(body.decode("utf-8")) == {"error": "unauthorized"}


def test_pair_start_authorized_returns_pairing_code() -> None:
    handler_type = _make_handler()
    status, _, body = _run_handler(
        handler_type, _build_request("POST", "/pair/start", token="secret")
    )
    assert status == 200
    payload = json.loads(body.decode("utf-8"))
    assert re.fullmatch(r"[0-9]{6}", payload["pairing_code"]) is not None


def test_pair_start_response_omits_permanent_token() -> None:
    handler_type = _make_handler(token="permanent-secret")
    _, _, body = _run_handler(
        handler_type,
        _build_request("POST", "/pair/start", token="permanent-secret"),
    )
    assert "permanent-secret" not in body.decode("utf-8")


def test_pair_start_replaces_previous_code(monkeypatch) -> None:
    codes = iter(["111111", "222222"])
    monkeypatch.setattr(
        "peep.bridge.generate_pairing_code", lambda: next(codes)
    )
    pairing_state = PairingState(code="999999")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    _, _, first = _run_handler(
        handler_type, _build_request("POST", "/pair/start", token="secret")
    )
    _, _, second = _run_handler(
        handler_type, _build_request("POST", "/pair/start", token="secret")
    )
    assert json.loads(first.decode("utf-8"))["pairing_code"] == "111111"
    assert json.loads(second.decode("utf-8"))["pairing_code"] == "222222"
    assert pairing_state.code == "222222"


def test_pair_start_rejects_non_empty_body() -> None:
    handler_type = _make_handler()
    request = _build_request(
        "POST", "/pair/start", token="secret", body=b"hello"
    )
    status, _, body = _run_handler(handler_type, request)
    assert status == 400
    assert json.loads(body.decode("utf-8")) == {
        "error": "pairing request body must be empty"
    }


def test_pair_complete_requires_active_code() -> None:
    handler_type = _make_handler()
    status, _, body = _run_handler(
        handler_type,
        _build_request("POST", "/pair/complete", pairing_code="123456"),
    )
    assert status == 401
    assert json.loads(body.decode("utf-8")) == {"error": "invalid pairing code"}


def test_pair_complete_missing_code_returns_401() -> None:
    handler_type = _make_handler()
    status, _, _ = _run_handler(
        handler_type, _build_request("POST", "/pair/complete")
    )
    assert status == 401


def test_pair_complete_wrong_code_returns_401() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    status, _, _ = _run_handler(
        handler_type,
        _build_request("POST", "/pair/complete", pairing_code="654321"),
    )
    assert status == 401


def test_pair_complete_correct_code_returns_permanent_token() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    status, _, body = _run_handler(
        handler_type,
        _build_request("POST", "/pair/complete", pairing_code="123456"),
    )
    assert status == 200
    assert json.loads(body.decode("utf-8")) == {"token": "secret"}


def test_pair_complete_successful_code_is_cleared() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    _run_handler(
        handler_type,
        _build_request("POST", "/pair/complete", pairing_code="123456"),
    )
    assert pairing_state.code is None


def test_pair_complete_code_cannot_be_reused() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    request = _build_request("POST", "/pair/complete", pairing_code="123456")
    assert _run_handler(handler_type, request)[0] == 200
    assert _run_handler(handler_type, request)[0] == 401


def test_pair_complete_rejects_non_empty_body() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    request = _build_request(
        "POST",
        "/pair/complete",
        pairing_code="123456",
        body=b"ignored",
    )
    status, _, body = _run_handler(handler_type, request)
    assert status == 400
    assert json.loads(body.decode("utf-8")) == {
        "error": "pairing request body must be empty"
    }


def test_pairing_code_comparison_is_exact() -> None:
    pairing_state = PairingState(code="123456")
    handler_type = create_bridge_handler(
        token="secret", pairing_state=pairing_state, runner=_runner_ok
    )
    status, _, _ = _run_handler(
        handler_type,
        _build_request("POST", "/pair/complete", pairing_code="123456 "),
    )
    assert status == 401


def test_pair_preflight_supports_pairing_header() -> None:
    handler_type = _make_handler()
    for path in ("/pair/start", "/pair/complete"):
        _, headers, _ = _run_handler(
            handler_type, _build_request("OPTIONS", path)
        )
        assert headers["access-control-allow-headers"] == (
            "Content-Type, X-PEEP-Token, X-PEEP-Pairing-Code"
        )


def test_pair_preflight_omits_wildcard_cors() -> None:
    handler_type = _make_handler()
    for path in ("/pair/start", "/pair/complete"):
        _, headers, _ = _run_handler(
            handler_type, _build_request("OPTIONS", path)
        )
        assert "access-control-allow-origin" not in headers


def test_pair_routes_leave_build_behavior_unchanged() -> None:
    handler_type = _make_handler()
    status, _, body = _run_handler(
        handler_type,
        _build_request("POST", "/build", token="secret", body=_json_body()),
    )
    assert status == 200
    assert json.loads(body.decode("utf-8")) == {
        "completed": False,
        "blocked": False,
        "exit_code": 0,
        "report": "",
    }


def test_server_creates_fresh_pairing_state() -> None:
    server = create_bridge_server(token="t", port=48130)
    try:
        state = server.RequestHandlerClass.bridge_pairing_state
        assert isinstance(state, PairingState)
        assert state.code is None
    finally:
        server.server_close()


def test_serve_bridge_explicit_token_does_not_load_identity(monkeypatch) -> None:
    calls: list[object] = []

    def fail() -> object:
        calls.append(True)
        raise AssertionError("identity must not be loaded")

    monkeypatch.setattr(
        "peep.bridge.load_or_create_bridge_identity", fail
    )
    server = _FakeBridgeServer()
    monkeypatch.setattr(
        "peep.bridge.create_bridge_server", lambda **kwargs: server
    )
    serve_bridge(token="t")
    assert calls == []


def test_serve_bridge_missing_token_loads_identity(monkeypatch) -> None:
    from peep.bridge_identity import BridgeIdentity

    identity = BridgeIdentity(token="a" * 64)
    captured: list[str] = []
    monkeypatch.setattr(
        "peep.bridge.load_or_create_bridge_identity", lambda: identity
    )
    server = _FakeBridgeServer()

    def fake_create_server(*, token: str, port: int) -> object:
        captured.append(token)
        return server

    monkeypatch.setattr(
        "peep.bridge.create_bridge_server", fake_create_server
    )
    serve_bridge(token=None)
    assert captured == [identity.token]


def test_serve_bridge_identity_errors_propagate(monkeypatch) -> None:
    def fail() -> object:
        raise ValueError("invalid bridge identity")

    monkeypatch.setattr(
        "peep.bridge.load_or_create_bridge_identity", fail
    )
    with pytest.raises(ValueError, match="invalid bridge identity"):
        serve_bridge(token=None)


def test_bridge_module_all_exact() -> None:
    assert bridge_module.__all__ == [
        "BRIDGE_HOST",
        "DEFAULT_BRIDGE_PORT",
        "MAX_REQUEST_BYTES",
        "TOKEN_HEADER",
        "PAIRING_CODE_HEADER",
        "BridgeResponse",
        "serialize_builder_result",
        "execute_bridge_request",
        "encode_bridge_payload",
        "create_bridge_handler",
        "create_bridge_server",
        "serve_bridge",
    ]


def test_package_exports_canonical_bridge_objects() -> None:
    assert peep.BRIDGE_HOST is bridge_module.BRIDGE_HOST
    assert peep.DEFAULT_BRIDGE_PORT is bridge_module.DEFAULT_BRIDGE_PORT
    assert peep.MAX_REQUEST_BYTES is bridge_module.MAX_REQUEST_BYTES
    assert peep.TOKEN_HEADER is bridge_module.TOKEN_HEADER
    assert peep.BridgeResponse is bridge_module.BridgeResponse
    assert peep.serialize_builder_result is bridge_module.serialize_builder_result
    assert peep.execute_bridge_request is bridge_module.execute_bridge_request
    assert peep.encode_bridge_payload is bridge_module.encode_bridge_payload
    assert peep.create_bridge_handler is bridge_module.create_bridge_handler
    assert peep.create_bridge_server is bridge_module.create_bridge_server
    assert peep.serve_bridge is bridge_module.serve_bridge
