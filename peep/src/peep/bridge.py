from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

from peep.api import run_builder_contract
from peep.bridge_identity import (
    PairingState,
    generate_pairing_code,
    load_or_create_bridge_identity,
)
from peep.result import BuilderResult

BRIDGE_HOST = "127.0.0.1"
DEFAULT_BRIDGE_PORT = 8765
TOKEN_HEADER = "X-PEEP-Token"
PAIRING_CODE_HEADER = "X-PEEP-Pairing-Code"
MAX_REQUEST_BYTES = 2_000_000

_PAIRING_ROUTES = ("/pair/start", "/pair/complete")
_ALLOWED_PREFLIGHT_HEADERS = "Content-Type, X-PEEP-Token, X-PEEP-Pairing-Code"


@dataclass(frozen=True, slots=True)
class BridgeResponse:
    status_code: int
    payload: dict[str, object]


def serialize_builder_result(
    result: BuilderResult,
) -> dict[str, object]:
    return {
        "completed": result.completed,
        "blocked": result.blocked,
        "exit_code": result.exit_code,
        "report": result.report,
    }


def execute_bridge_request(
    *,
    expected_token: str,
    supplied_token: str | None,
    body: bytes,
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> BridgeResponse:
    if supplied_token != expected_token:
        return BridgeResponse(
            status_code=401,
            payload={"error": "unauthorized"},
        )
    try:
        decoded_body = body.decode("utf-8")
    except UnicodeDecodeError:
        return BridgeResponse(
            status_code=400,
            payload={"error": "request body must be valid UTF-8"},
        )
    try:
        parsed = json.loads(decoded_body)
    except json.JSONDecodeError:
        return BridgeResponse(
            status_code=400,
            payload={"error": "request body must be valid JSON"},
        )
    if not isinstance(parsed, dict) or set(parsed.keys()) != {
        "builder",
        "contract",
    }:
        return BridgeResponse(
            status_code=400,
            payload={"error": "request must contain exactly builder and contract"},
        )
    builder_name = parsed["builder"]
    contract = parsed["contract"]
    if not isinstance(builder_name, str) or not isinstance(contract, str):
        return BridgeResponse(
            status_code=400,
            payload={"error": "builder and contract must be strings"},
        )
    try:
        result = runner(builder_name, contract)
    except ValueError as exc:
        return BridgeResponse(
            status_code=400,
            payload={"error": str(exc)},
        )
    except RuntimeError as exc:
        return BridgeResponse(
            status_code=409,
            payload={"error": str(exc)},
        )
    except Exception:
        return BridgeResponse(
            status_code=500,
            payload={"error": "builder execution failed"},
        )
    return BridgeResponse(
        status_code=200,
        payload=serialize_builder_result(result),
    )


def encode_bridge_payload(
    payload: dict[str, object],
) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def create_bridge_handler(
    *,
    token: str,
    pairing_state: PairingState,
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> type[BaseHTTPRequestHandler]:
    if not token:
        raise ValueError("bridge token must not be empty")

    class BridgeHandler(BaseHTTPRequestHandler):
        bridge_token: ClassVar[str] = token
        bridge_runner: ClassVar[Callable[[str, str], BuilderResult]] = runner
        bridge_pairing_state: ClassVar[PairingState] = pairing_state

        def log_message(
            self,
            format: str,
            *args: object,
        ) -> None:
            return None

        def do_GET(self) -> None:
            if self.path == "/health":
                self._send_payload(200, {"status": "ok"})
            else:
                self._send_payload(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path == "/build":
                self._handle_build()
                return
            if self.path == "/pair/start":
                self._handle_pair_start()
                return
            if self.path == "/pair/complete":
                self._handle_pair_complete()
                return
            self._send_payload(404, {"error": "not found"})

        def _pairing_body_issue(self) -> bool:
            length_header = self.headers.get("Content-Length")
            if length_header is None:
                return False
            try:
                length = int(length_header, 10)
            except ValueError:
                return True
            return length != 0

        def _handle_pair_start(self) -> None:
            if self._pairing_body_issue():
                self._send_payload(
                    400, {"error": "pairing request body must be empty"}
                )
                return
            supplied_token = self.headers.get(TOKEN_HEADER)
            if supplied_token != type(self).bridge_token:
                self._send_payload(401, {"error": "unauthorized"})
                return
            code = generate_pairing_code()
            type(self).bridge_pairing_state.code = code
            self._send_payload(200, {"pairing_code": code})

        def _handle_pair_complete(self) -> None:
            if self._pairing_body_issue():
                self._send_payload(
                    400, {"error": "pairing request body must be empty"}
                )
                return
            supplied_code = self.headers.get(PAIRING_CODE_HEADER)
            active_code = type(self).bridge_pairing_state.code
            if active_code is None or supplied_code != active_code:
                self._send_payload(401, {"error": "invalid pairing code"})
                return
            type(self).bridge_pairing_state.code = None
            self._send_payload(200, {"token": type(self).bridge_token})

        def _handle_build(self) -> None:
            length_header = self.headers.get("Content-Length")
            if length_header is None:
                self._send_payload(411, {"error": "content length required"})
                return
            try:
                length = int(length_header, 10)
            except ValueError:
                self._send_payload(400, {"error": "invalid content length"})
                return
            if length < 0:
                self._send_payload(400, {"error": "invalid content length"})
                return
            if length > MAX_REQUEST_BYTES:
                self._send_payload(413, {"error": "request body too large"})
                return
            body = self.rfile.read(length)
            supplied_token = self.headers.get(TOKEN_HEADER)
            response = execute_bridge_request(
                expected_token=self.bridge_token,
                supplied_token=supplied_token,
                body=body,
                runner=type(self).bridge_runner,
            )
            self._send_payload(response.status_code, response.payload)

        def do_OPTIONS(self) -> None:
            if self.path not in ("/build", "/pair/start", "/pair/complete"):
                self._send_payload(404, {"error": "not found"})
                return
            self.send_response(204)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers", _ALLOWED_PREFLIGHT_HEADERS
            )
            self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def _send_payload(
            self,
            status_code: int,
            payload: dict[str, object],
        ) -> None:
            body = encode_bridge_payload(payload)
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if status_code != 204:
                self.wfile.write(body)

    return BridgeHandler


def create_bridge_server(
    *,
    token: str,
    port: int = DEFAULT_BRIDGE_PORT,
    runner: Callable[[str, str], BuilderResult] = run_builder_contract,
) -> HTTPServer:
    if not token:
        raise ValueError("bridge token must not be empty")
    if not (1 <= port <= 65535):
        raise ValueError("bridge port must be between 1 and 65535")
    pairing_state = PairingState()
    return HTTPServer(
        (BRIDGE_HOST, port),
        create_bridge_handler(
            token=token,
            pairing_state=pairing_state,
            runner=runner,
        ),
    )


def serve_bridge(
    *,
    token: str | None = None,
    port: int = DEFAULT_BRIDGE_PORT,
) -> None:
    if token is None:
        token = load_or_create_bridge_identity().token
    server = create_bridge_server(token=token, port=port)
    try:
        server.serve_forever()
    finally:
        server.server_close()


__all__ = [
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
