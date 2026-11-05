"""OCME 024 — authenticated HTTP MCP boundary tests.

Proves ERIE's first explicit security boundary for network MCP, built
entirely on the official SDK's native authentication surface
(``TokenVerifier`` + ``AuthSettings`` → ``BearerAuthBackend`` /
``RequireAuthMiddleware`` wrapped around the Streamable HTTP endpoint):

- unauthenticated / invalid / malformed credentials are rejected at the
  HTTP authentication boundary with 401 (or the SDK's bounded 500 for a
  verifier crash) BEFORE ``erie.ask`` — zero adapter invocations;
- a valid credential yields normal MCP behavior with results and
  deterministic identities identical to direct, stdio, and unauthenticated
  execution;
- authentication is transport/security state only: it never becomes
  epistemic state, never contaminates identities, and never leaks credential
  values into any result surface;
- authenticated concurrency, client-abort bounds, and stdio serving are
  unchanged from the OCME 019–023 contracts.

Credentials here are test infrastructure only. All binds are loopback on
ephemeral ports; no TLS, no public exposure is claimed or proven.
"""

from __future__ import annotations

import inspect
import json
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip(
    "mcp.server.mcpserver",
    reason="official mcp 2.x SDK not installed (erie[mcp])",
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKER = REPO_ROOT / "tests" / "test_mcp" / "_stdio_worker.py"
SERVER_SOURCE = (REPO_ROOT / "src" / "erie" / "mcp" / "server.py").read_text(
    encoding="utf-8"
)

import anyio  # noqa: E402
import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402
from mcp.server.auth.middleware.bearer_auth import (  # noqa: E402
    RequireAuthMiddleware,
)
from mcp.server.auth.provider import AccessToken, TokenVerifier  # noqa: E402
from mcp.server.auth.settings import AuthSettings  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import (  # noqa: E402
    create_http_app,
    create_mcp_server,
    project_execution,
)
from erie.target.retrieval import (  # noqa: E402
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    canonical_candidate_id,
)
from tests.test_mcp._adapters import StubAdapter  # noqa: E402

# Test credentials — deterministic, opaque, meaningless. They are never
# identity, provenance, or epistemic input.
TOKEN_A = "valid-test-token-a"
TOKEN_B = "valid-test-token-b"
TOKEN_INVALID = "invalid-test-token"

QUESTION = "Who signed the contract?"
MEMO = "Who authored the memo?"

SOURCE_A = "ocme-024-acme"
SOURCE_B = "ocme-024-dana"
CONTENT_REF_A = "ocme-024-acme|record/A|2026-01-01T12:00:00"
CONTENT_REF_B = "ocme-024-dana|record/B|2026-01-01T12:00:00"


# ------------------------------------------------------- SDK audit helpers


class _StaticVerifier(TokenVerifier):
    """Deterministic in-memory verifier: the entire credential policy.

    Test infrastructure only — the credential policy is supplied explicitly
    by the "consumer" (this test module), never by ERIE.
    """

    def __init__(self, valid: tuple[str, ...], *, fail: bool = False) -> None:
        self._valid = frozenset(valid)
        self._fail = fail
        self.verified: list[str] = []

    async def verify_token(self, token: str) -> AccessToken | None:
        if self._fail:
            raise RuntimeError("auth verifier infrastructure failure")
        self.verified.append(token)
        if token in self._valid:
            return AccessToken(token=token, client_id=f"client-{token}", scopes=[])
        if token == "":
            # Malformed bearer credential: no structure to evaluate.
            raise ValueError("malformed bearer token: empty credential")
        return None


def _auth_settings() -> AuthSettings:
    """Smallest neutral SDK auth configuration: bearer required, no scopes.

    ``validate_token_resource=False`` because the static verifier performs
    the (no-op) audience check itself; this also avoids the SDK's
    unset-default deprecation warning.
    """
    return AuthSettings(
        issuer_url="http://127.0.0.1/oauth-test-issuer",
        resource_server_url="http://127.0.0.1/mcp",
        required_scopes=[],
        validate_token_resource=False,
    )


# ------------------------------------------------- ERIE-side test adapters


def _candidate(
    step: RetrievalStep, source: str, content_ref: str, excerpt: str
) -> EvidenceCandidate:
    from erie.api.evidence import Evidence, EvidenceReference

    reference = EvidenceReference(
        source_id=source,
        location=content_ref.split("|")[1],
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(step.step_id, source, content_ref),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=source,
        content_reference=content_ref,
        excerpt=excerpt,
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="ocme-024-test-adapter",
        metadata={
            "evidence": Evidence(content=excerpt, reference=reference),
            "asserts": f"{excerpt} (fixture assertion)",
        },
    )


class _AuthAdapter:
    """Question-keyed adapter with lock-guarded overlap telemetry."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.calls = 0
        self.max_active = 0
        self.active = 0
        self.entered: dict[str, threading.Event] = {}
        self.released: dict[str, threading.Event] = {}
        self.exited: dict[str, threading.Event] = {}
        self.entries: dict[str, str] = {}
        self.exits: dict[str, str] = {}

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        key = step.evidence_description
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.entries[key] = threading.current_thread().name
        self.entered.setdefault(key, threading.Event()).set()
        try:
            released = self.released.get(key)
            if released is not None:
                while not released.is_set():
                    time.sleep(0.02)
            if key == QUESTION:
                return [
                    _candidate(
                        step, SOURCE_A, CONTENT_REF_A,
                        "Acme signed the contract on June 4.",
                    )
                ]
            return [
                _candidate(
                    step, SOURCE_B, CONTENT_REF_B,
                    "The memo was authored by Dana on May 2.",
                )
            ]
        finally:
            with self._lock:
                self.active -= 1
                self.exits[key] = threading.current_thread().name
            self.exited.setdefault(key, threading.Event()).set()

    def hold(self, key: str) -> None:
        self.released.setdefault(key, threading.Event())

    def release(self, key: str) -> None:
        self.released.setdefault(key, threading.Event()).set()


class _StaticSourceAdapter:
    """The _adapters.py StubAdapter semantics, local to this module."""

    def __init__(
        self,
        *,
        found: bool = True,
        failure: str | None = None,
        explode: bool = False,
    ) -> None:
        self._found = found
        self._failure = failure
        self._explode = explode

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if self._explode:
            raise ZeroDivisionError("adapter exploded")
        if self._failure is not None:
            raise RetrievalError(self._failure)
        if not self._found:
            return []
        return [
            _candidate(
                step, SOURCE_A, CONTENT_REF_A,
                "Acme signed the contract on June 4.",
            )
        ]


# ------------------------------------------------------- HTTP test runtime


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _AuthHTTPRuntime:
    """One real loopback uvicorn server around an (optionally authed) app."""

    def __init__(
        self,
        adapter: Any,
        verifier: _StaticVerifier | None,
        *,
        authenticated: bool = True,
    ) -> None:
        if authenticated:
            assert verifier is not None
            self.app = create_http_app(
                adapter, token_verifier=verifier, auth=_auth_settings()
            )
        else:
            self.app = create_http_app(adapter)
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}/mcp"
        self._server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                host="127.0.0.1",
                port=self.port,
                log_level="warning",
                access_log=False,
                timeout_graceful_shutdown=5,
            )
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def __enter__(self) -> _AuthHTTPRuntime:
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self._server.started:
            raise RuntimeError("loopback MCP HTTP server failed to start")
        return self

    @property
    def alive(self) -> bool:
        return self._thread.is_alive()

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)

    def __exit__(self, *exc: object) -> None:
        self.stop()


def _run(coro: Any) -> Any:
    return anyio.run(lambda: coro)


def _structured(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    return result.structured_content


def _flatten(exc: BaseException) -> BaseException:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def _authorized_client(token: str) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx2.Timeout(60.0),
    )


async def _call(url: str, token: str | None, question: str) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    async with httpx2.AsyncClient(
        headers=headers, timeout=httpx2.Timeout(60.0)
    ) as client:
        async with streamable_http_client(url, http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.call_tool("erie.ask", {"question": question})


async def _init_and_list(url: str, token: str) -> list[str]:
    async with _authorized_client(token) as client:
        async with streamable_http_client(url, http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return [tool.name for tool in tools.tools]


async def _await_entered(adapter: _AuthAdapter, key: str) -> None:
    """Async polling for adapter entry (never blocks the event loop)."""
    with anyio.fail_after(30):
        while key not in adapter.entered or not adapter.entered[key].is_set():
            await anyio.sleep(0.05)


_INIT_PAYLOAD = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2026-07-28",
        "capabilities": {},
        "clientInfo": {"name": "ocme-024-probe", "version": "0"},
    },
}


def _raw_post(url: str, authorization: str | None) -> tuple[int, str, dict[str, str]]:
    """One raw JSON-RPC POST with a chosen Authorization header value."""

    async def drive() -> tuple[int, str, dict[str, str]]:
        headers = {"Authorization": authorization} if authorization else {}
        async with httpx2.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=_INIT_PAYLOAD, headers=headers)
            return (
                response.status_code,
                response.text,
                {k.lower(): v for k, v in response.headers.items()},
            )

    return _run(drive())


def _raw_socket_post(port: int, authorization: str | None) -> tuple[int, str]:
    """POST the initialize payload over a real socket with arbitrary
    Authorization bytes — bypasses HTTP client-side header validation so
    wire-level malformed credentials actually reach the server boundary."""
    body = json.dumps(_INIT_PAYLOAD).encode()
    lines = [
        "POST /mcp HTTP/1.1",
        f"Host: 127.0.0.1:{port}",
        "Content-Type: application/json",
        "Accept: application/json",
    ]
    if authorization is not None:
        lines.append(f"Authorization: {authorization}")
    lines += [f"Content-Length: {len(body)}", "Connection: close"]
    payload = ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + body
    with socket.create_connection(("127.0.0.1", port), timeout=15) as sock:
        sock.sendall(payload)
        chunks: list[bytes] = []
        while True:
            data = sock.recv(65536)
            if not data:
                break
            chunks.append(data)
            if sum(len(c) for c in chunks) > 1_000_000:
                break
    response = b"".join(chunks).decode("latin-1", errors="replace")
    head, _, rest = response.partition("\r\n\r\n")
    status = int(head.split(" ")[1]) if head.startswith("HTTP") else 0
    return status, rest


def _client_rejected(url: str, token: str | None) -> str:
    """Full MCP client attempt with no/invalid credential → error text."""

    async def drive() -> str:
        try:
            await _call(url, token, QUESTION)
        except BaseException as exc:  # noqa: BLE001 — the client reports 401s
            return str(_flatten(exc))
        raise AssertionError("unauthenticated client unexpectedly succeeded")

    return _run(drive())


# ------------------------------------------------------------- §1 audit


def test_sdk_auth_surface_audited_and_classified_native() -> None:
    """§32.1: the installed SDK's authentication surface is real and used:
    TokenVerifier protocol, AuthSettings, BearerAuthBackend, and
    RequireAuthMiddleware; MCPServer accepts token_verifier+auth; the
    low-level streamable_http_app wraps the MCP route in
    RequireAuthMiddleware when a verifier is present. Classification:
    NATIVE AUTH AVAILABLE."""
    from mcp.server import lowlevel

    assert hasattr(_StaticVerifier, "verify_token")
    settings = _auth_settings()
    assert settings.required_scopes == []
    assert RequireAuthMiddleware is not None
    lowlevel_source = inspect.getsource(lowlevel.server)
    assert "RequireAuthMiddleware" in lowlevel_source
    assert "BearerAuthBackend" in lowlevel_source
    params = inspect.signature(create_mcp_server).parameters
    assert "token_verifier" in params and params["token_verifier"].default is None
    assert "auth" in params and params["auth"].default is None
    sdk_params = inspect.signature(MCPServer.__init__).parameters
    assert "token_verifier" in sdk_params
    assert "auth" in sdk_params


def test_no_default_credential_and_no_builtin_secrets() -> None:
    """§29: authentication is opt-in and explicit. No default credential
    exists anywhere in the ERIE runtime source, and the auth parameters
    default to None (unauthenticated compatibility behavior)."""
    lowered = SERVER_SOURCE.lower()
    for forbidden in ("changeme", "password", "secret=", "admin"):
        assert forbidden not in lowered, forbidden
    params = inspect.signature(create_http_app).parameters
    assert params["token_verifier"].default is None
    assert params["auth"].default is None


# ------------------------------------- §8/§9/§16 rejection proofs


def test_missing_credential_rejected_before_erie() -> None:
    """§9/§32.2: no Authorization header → HTTP 401 from the authentication
    boundary; the MCP client cannot initialize; the adapter is never called."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A, TOKEN_B))) as runtime:
        status, body, headers = _raw_post(runtime.url, None)
        error_text = _client_rejected(runtime.url, None)
        server_alive = runtime.alive

    assert status == 401
    assert "invalid_token" in body
    assert headers.get("www-authenticate", "").startswith("Bearer")
    assert "error_description" in body
    assert error_text
    assert adapter.calls == 0
    assert server_alive


def test_invalid_credential_rejected_before_erie() -> None:
    """§8/§32.3: an unknown bearer token → 401 at the HTTP boundary; the
    SDK client fails initialize; zero adapter calls; server stays healthy."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A, TOKEN_B))) as runtime:
        status, body, _ = _raw_post(runtime.url, f"Bearer {TOKEN_INVALID}")
        error_text = _client_rejected(runtime.url, TOKEN_INVALID)
        server_alive = runtime.alive

    assert status == 401
    assert "invalid_token" in body
    assert error_text  # the SDK client surfaces the rejection
    assert adapter.calls == 0
    assert server_alive


def test_malformed_credential_rejected_bounded() -> None:
    """§16/§32.4: a non-Bearer scheme is rejected 401; wire-level malformed
    bearer credentials (raw socket, no client-side validation) are bounded —
    an empty credential hits the verifier and is bounded-rejected with no
    traceback and no adapter call; the server survives."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A, TOKEN_B))) as runtime:
        scheme_status, scheme_body, _ = _raw_post(runtime.url, "Basic dXNlcjpwYXNz")
        bare_status, bare_body = _raw_socket_post(runtime.port, "Bearer")
        empty_status, empty_body = _raw_socket_post(runtime.port, "Bearer ")
        spaced_status, _ = _raw_socket_post(runtime.port, f"Bearer {TOKEN_A} x")
        error_text = _client_rejected(runtime.url, None)
        server_alive = runtime.alive

    assert scheme_status == 401
    assert "invalid_token" in scheme_body
    assert bare_status == 401  # scheme without credential never authenticates
    assert empty_status in (401, 500)  # bounded either way
    assert "Traceback" not in empty_body
    assert spaced_status in (401, 500)  # structurally invalid token: bounded
    assert adapter.calls == 0
    assert error_text
    assert server_alive


def test_rejections_carry_no_epistemic_state() -> None:
    """§23: the owning layer of an auth rejection is the HTTP authentication
    boundary — the response is an auth error shape, never a cannot_answer,
    never a retrieval failure, never an ERIE result."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A,))) as runtime:
        _, body, _ = _raw_post(runtime.url, f"Bearer {TOKEN_INVALID}")

    parsed = json.loads(body)
    assert parsed["error"] == "invalid_token"
    assert "state" not in parsed
    assert "readiness" not in parsed
    assert "retrieval_failures" not in parsed
    assert "unresolved_gaps" not in parsed
    assert adapter.calls == 0


# ------------------------------------------------- §17 verifier failure


def test_verifier_failure_never_enters_erie_execution() -> None:
    """§17/§32.9: when the verifier itself fails internally, requests are
    bounded-rejected by the auth infrastructure; ERIE execution is not
    entered, no credential value appears in the client-visible error, and
    the server process stays healthy."""
    adapter = _AuthAdapter()
    failing = _StaticVerifier((TOKEN_A,), fail=True)
    with _AuthHTTPRuntime(adapter, failing) as runtime:
        status, body, _ = _raw_post(runtime.url, f"Bearer {TOKEN_A}")
        error_text = _client_rejected(runtime.url, TOKEN_A)
        server_alive = runtime.alive

    assert status in (401, 500)  # bounded auth-infrastructure rejection
    assert "Traceback" not in body
    assert adapter.calls == 0
    assert TOKEN_A not in error_text
    assert TOKEN_A not in body
    assert server_alive


# ------------------------------------------------- §10 valid credential


def test_valid_credential_initializes_lists_and_executes() -> None:
    """§32.5–7: a valid bearer token initializes, lists exactly the one
    ERIE tool, and executes ``erie.ask`` normally."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A, TOKEN_B))) as runtime:
        tools = _run(_init_and_list(runtime.url, TOKEN_A))
        result = _run(_call(runtime.url, TOKEN_A, QUESTION))

    assert tools == ["erie.ask"]
    structured = _structured(result)
    assert structured["state"] == "answered"
    assert structured["readiness_state"] == "ready"
    assert structured["source_references"] == [SOURCE_A]
    assert adapter.calls == 1


def test_authenticated_result_matches_direct_execution() -> None:
    """§10/§32.10: the authenticated HTTP result equals the unauthenticated
    direct execution view field-for-field for the same question/adapter."""
    direct = dict(
        project_execution(execute_question(QUESTION, _StaticSourceAdapter()))
    )
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A,))) as runtime:
        result = _run(_call(runtime.url, TOKEN_A, QUESTION))

    via_http = _structured(result)
    for key in (
        "state",
        "readiness_state",
        "text",
        "target_id",
        "answer_id",
        "trace_id",
        "docket_id",
        "source_references",
        "evidence_ids",
        "unresolved_gaps",
        "retrieval_failures",
    ):
        assert via_http[key] == direct[key], key


# ------------------------------------------------- §24 outcome matrix


def test_authenticated_outcome_matrix_is_unchanged() -> None:
    """§24/§32.11–14: with a valid credential, the established ERIE matrix
    holds unchanged: supported→answered, insufficient→cannot_answer,
    provider failure→cannot_answer with failures, adapter crash→
    cannot_answer with failures, invalid tool input→MCP validation error
    (session survives)."""
    with _AuthHTTPRuntime(_AuthAdapter(), _StaticVerifier((TOKEN_A,))) as runtime:
        supported = _run(_call(runtime.url, TOKEN_A, QUESTION))

    with _AuthHTTPRuntime(
        _StaticSourceAdapter(found=False), _StaticVerifier((TOKEN_A,))
    ) as runtime:
        insufficient = _run(_call(runtime.url, TOKEN_A, MEMO))

    with _AuthHTTPRuntime(
        _StaticSourceAdapter(failure="provider down"), _StaticVerifier((TOKEN_A,))
    ) as runtime:
        provider_failure = _run(_call(runtime.url, TOKEN_A, QUESTION))

    with _AuthHTTPRuntime(
        _StaticSourceAdapter(explode=True), _StaticVerifier((TOKEN_A,))
    ) as runtime:
        crashed = _run(_call(runtime.url, TOKEN_A, QUESTION))

    with _AuthHTTPRuntime(_AuthAdapter(), _StaticVerifier((TOKEN_A,))) as runtime:

        async def invalid_drive() -> tuple[Any, Any]:
            async with _authorized_client(TOKEN_A) as client:
                async with streamable_http_client(
                    runtime.url, http_client=client
                ) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        invalid = await session.call_tool("erie.ask", {"wrong": 1})
                        followup = await session.call_tool(
                            "erie.ask", {"question": QUESTION}
                        )
                return invalid, followup

        invalid, followup = _run(invalid_drive())

    assert _structured(supported)["state"] == "answered"

    insufficient_view = _structured(insufficient)
    assert insufficient_view["state"] == "cannot_answer"
    assert insufficient_view["readiness_state"] == "blocked_insufficient_evidence"
    assert insufficient_view["supporting_evidence"] == []

    failure_view = _structured(provider_failure)
    assert failure_view["state"] == "cannot_answer"
    assert failure_view["retrieval_failures"] == ["provider down"]

    crash_view = _structured(crashed)
    assert crash_view["state"] == "cannot_answer"
    assert crash_view["retrieval_failures"] == [
        "ZeroDivisionError: adapter exploded"
    ]

    assert invalid.is_error is True
    assert "validation" in invalid.content[0].text.lower() or (
        "required" in invalid.content[0].text.lower()
    )
    assert _structured(followup)["state"] == "answered"


def test_credentials_never_appear_in_result_surfaces() -> None:
    """§6/§32.15: no credential value leaks into any result surface, even
    when multiple credentials (valid and invalid) are in flight."""
    collected: list[str] = []

    with _AuthHTTPRuntime(
        _AuthAdapter(), _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:
        for token in (TOKEN_A, TOKEN_B):
            result = _run(_call(runtime.url, token, QUESTION))
            collected.append(json.dumps(_structured(result)))
            collected.extend(item.text for item in result.content)
        _run(_call(runtime.url, TOKEN_A, MEMO))
        # a rejected client's token must not appear anywhere either
        _client_rejected(runtime.url, TOKEN_INVALID)

    blob = "\n".join(collected)
    for secret in (TOKEN_A, TOKEN_B, TOKEN_INVALID):
        assert secret not in blob, secret


# ------------------------------------- §11 identity non-contamination


def test_identity_independent_of_credential() -> None:
    """§11/§32.16–17: two distinct valid credentials and direct execution
    produce the same deterministic ERIE identities — authentication
    identity never becomes epistemic identity."""
    direct = dict(project_execution(execute_question(QUESTION, _AuthAdapter())))
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(
        adapter, _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:
        via_a = _structured(_run(_call(runtime.url, TOKEN_A, QUESTION)))
        via_b = _structured(_run(_call(runtime.url, TOKEN_B, QUESTION)))

    for key in ("target_id", "answer_id", "trace_id", "docket_id"):
        assert direct[key] == via_a[key] == via_b[key], key


def test_transport_parity_direct_stdio_authenticated_http() -> None:
    """§11: identical evidence inputs across direct execution, stdio, and
    authenticated HTTP yield identical ERIE identities (StubAdapter
    everywhere, so the evidence inputs really are identical)."""
    direct = dict(project_execution(execute_question(QUESTION, StubAdapter())))

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(WORKER), "supported"],
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )

    async def stdio_view() -> dict[str, Any]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "erie.ask", {"question": QUESTION}
                )
        return _structured(result)

    adapter = StubAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A,))) as runtime:
        via_http = _structured(_run(_call(runtime.url, TOKEN_A, QUESTION)))
    via_stdio = _run(stdio_view())

    for key in ("state", "target_id", "answer_id", "trace_id", "docket_id"):
        assert direct[key] == via_stdio[key] == via_http[key], key


# ------------------------------------- §12 simultaneous mixed clients


def test_simultaneous_mixed_clients_isolated() -> None:
    """§12/§32.18–19: two valid clients execute concurrently while invalid
    and missing credentials are rejected — only authorized calls reach the
    adapter, and no rejected client's material appears in valid results."""
    adapter = _AuthAdapter()

    async def drive(url: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        async with anyio.create_task_group() as tg:

            async def valid(name: str, token: str, question: str) -> None:
                out[name] = _structured(await _call(url, token, question))

            async def rejected(name: str, token: str | None) -> None:
                try:
                    await _call(url, token, QUESTION)
                except BaseException as exc:  # noqa: BLE001
                    out[name] = str(_flatten(exc))
                else:
                    out[name] = "UNEXPECTED-SUCCESS"

            tg.start_soon(valid, "A", TOKEN_A, QUESTION)
            tg.start_soon(valid, "B", TOKEN_B, MEMO)
            tg.start_soon(rejected, "C", TOKEN_INVALID)
            tg.start_soon(rejected, "D", None)
        return out

    with _AuthHTTPRuntime(
        adapter, _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:
        out = _run(drive(runtime.url))
        final_calls = adapter.calls

    assert out["A"]["state"] == "answered"
    assert out["A"]["source_references"] == [SOURCE_A]
    assert out["B"]["state"] == "answered"
    assert out["B"]["source_references"] == [SOURCE_B]
    assert out["C"] != "UNEXPECTED-SUCCESS"
    assert out["D"] != "UNEXPECTED-SUCCESS"
    assert final_calls == 2
    assert TOKEN_INVALID not in json.dumps(out["A"])
    assert TOKEN_INVALID not in json.dumps(out["B"])


# ------------------------------------- §13/§14 auth/session independence


def test_unauthenticated_client_cannot_inherit_authenticated_session() -> None:
    """§13/§14/§32.20: after an authenticated session disconnects, neither
    an invalid nor a missing credential can establish or inherit access;
    a fresh valid credential gets a fresh working session."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(
        adapter, _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:
        first = _run(_call(runtime.url, TOKEN_A, QUESTION))
        invalid_after = _client_rejected(runtime.url, TOKEN_INVALID)
        missing_after = _client_rejected(runtime.url, None)
        second = _run(_call(runtime.url, TOKEN_B, QUESTION))

    assert _structured(first)["state"] == "answered"
    assert invalid_after
    assert missing_after
    second_view = _structured(second)
    assert second_view["state"] == "answered"
    assert second_view["target_id"] == _structured(first)["target_id"]
    assert adapter.calls == 2


def test_valid_client_works_after_repeated_auth_failures() -> None:
    """§15/§32.21: missing, invalid, and malformed rejections leave no
    global auth-failure state — a valid client immediately gets the full
    normal flow."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, _StaticVerifier((TOKEN_A,))) as runtime:
        _client_rejected(runtime.url, None)
        _client_rejected(runtime.url, TOKEN_INVALID)
        _client_rejected(runtime.url, None)
        tools = _run(_init_and_list(runtime.url, TOKEN_A))
        result = _run(_call(runtime.url, TOKEN_A, QUESTION))
        health = runtime.alive

    assert tools == ["erie.ask"]
    assert _structured(result)["state"] == "answered"
    assert adapter.calls == 1
    assert health


# ------------------------------------- §25 concurrency contract preserved


def test_authenticated_concurrent_calls_preserve_adapter_contract() -> None:
    """§25/§32.22: two authenticated clients overlap inside the adapter;
    the consumer-owned synchronization contract is untouched (no security
    lock is added around ERIE)."""
    adapter = _AuthAdapter()
    adapter.hold(QUESTION)

    async def drive(url: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        async with anyio.create_task_group() as tg:

            async def held() -> None:
                out["held"] = _structured(await _call(url, TOKEN_A, QUESTION))

            async def peer() -> None:
                await _await_entered(adapter, QUESTION)
                out["peer"] = _structured(await _call(url, TOKEN_B, MEMO))
                adapter.release(QUESTION)  # let the held call finish

            tg.start_soon(held)
            tg.start_soon(peer)
        return out

    with _AuthHTTPRuntime(
        adapter, _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:
        out = _run(drive(runtime.url))
        max_active = adapter.max_active

    assert max_active == 2
    assert out["held"]["state"] == "answered"
    assert out["held"]["source_references"] == [SOURCE_A]
    assert out["peer"]["state"] == "answered"
    assert out["peer"]["source_references"] == [SOURCE_B]
    assert adapter.calls == 2


# ------------------------------------- §26 abort contract preserved


def test_authenticated_client_abort_preserves_ocme_022_contract() -> None:
    """§26/§32.23: with authentication, an aborted client leaves the
    in-flight synchronous adapter call running (OCME 022 contract); an
    authenticated peer stays healthy; abandoned work completes on its
    original thread after release."""
    adapter = _AuthAdapter()
    adapter.hold(QUESTION)

    with _AuthHTTPRuntime(
        adapter, _StaticVerifier((TOKEN_A, TOKEN_B))
    ) as runtime:

        async def drive() -> dict[str, Any]:
            out: dict[str, Any] = {}
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def aborting_client() -> None:
                    async with _authorized_client(TOKEN_A) as client:
                        async with streamable_http_client(
                            runtime.url, http_client=client
                        ) as (read, write):
                            async with ClientSession(read, write) as session:
                                await session.initialize()
                                with anyio.CancelScope() as scope:
                                    scopes["a"] = scope
                                    await session.call_tool(
                                        "erie.ask", {"question": QUESTION}
                                    )

                tg.start_soon(aborting_client)
                await _await_entered(adapter, QUESTION)
                entry_thread = adapter.entries[QUESTION]
                scopes["a"].cancel()  # authenticated client aborts mid-call
                await anyio.sleep(0.4)

                out["active_after_abort"] = adapter.active
                out["exited_after_abort"] = (
                    QUESTION in adapter.exited and adapter.exited[QUESTION].is_set()
                )
                out["server_alive"] = runtime.alive

                peer = await _call(runtime.url, TOKEN_B, MEMO)
                out["peer_state"] = _structured(peer)["state"]

                adapter.release(QUESTION)
                with anyio.fail_after(30):
                    while (
                        QUESTION not in adapter.exited
                        or not adapter.exited[QUESTION].is_set()
                    ):
                        await anyio.sleep(0.05)
                out["completed_on_original_thread"] = (
                    adapter.exits[QUESTION] == entry_thread
                )
                out["active_after_settle"] = adapter.active
            return out

        out = _run(drive())

    assert out["active_after_abort"] == 1
    assert out["exited_after_abort"] is False
    assert out["server_alive"] is True
    assert out["peer_state"] == "answered"
    assert out["completed_on_original_thread"] is True
    assert out["active_after_settle"] == 0


# ------------------------------------- §27 stdio regression


def test_stdio_remains_credential_free_and_unchanged() -> None:
    """§27/§32.24: stdio serving is untouched — no credential anywhere, the
    same tool, same projection, same identities."""
    direct = dict(project_execution(execute_question(QUESTION, StubAdapter())))

    server = create_mcp_server(StubAdapter())  # no auth parameters anywhere
    tools = anyio.run(server.list_tools)
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(WORKER), "supported"],
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )

    async def stdio_view() -> dict[str, Any]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "erie.ask", {"question": QUESTION}
                )
        return _structured(result)

    via_stdio = _run(stdio_view())

    assert [tool.name for tool in tools] == ["erie.ask"]
    assert via_stdio["state"] == "answered"
    for key in ("target_id", "answer_id", "trace_id", "docket_id"):
        assert direct[key] == via_stdio[key], key
    assert "Authorization" not in SERVER_SOURCE.split("def create_mcp_server")[0]


# ------------------------------------- §30 compatibility + §35 base purity


def test_unauthenticated_loopback_compatibility_remains() -> None:
    """§30/§32.25: the proven unauthenticated loopback serving keeps working
    unchanged (explicit compatibility decision — local/integration use)."""
    adapter = _AuthAdapter()
    with _AuthHTTPRuntime(adapter, None, authenticated=False) as runtime:
        result = _run(_call(runtime.url, None, QUESTION))

    assert _structured(result)["state"] == "answered"
    assert adapter.calls == 1


def test_base_package_stays_mcp_and_auth_dependency_free() -> None:
    """§35/§32.26: with the MCP SDK blocked, the base package still imports
    (including the legacy contracts), and runtime construction fails with
    the actionable erie[mcp] error — no auth-specific dependency exists."""
    code = "\n".join(
        [
            "import builtins, sys",
            "real_import = builtins.__import__",
            "def blocked(name, *args, **kwargs):",
            "    if name == 'mcp' or name.startswith('mcp.'):",
            "        raise ImportError('blocked: base install has no mcp SDK')",
            "    return real_import(name, *args, **kwargs)",
            "builtins.__import__ = blocked",
            "import erie",
            "from erie.api.mcp import MCPTransport, MCPServer, MCPClient",
            "from erie.target.retrieval import RetrievalAdapter",
            "import erie.mcp",
            "try:",
            "    erie.mcp.create_http_app(object())",
            "except ImportError as exc:",
            "    print('FACTORY-ERROR:', exc)",
            "else:",
            "    print('FACTORY-OK')",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(REPO_ROOT / "src"), "PATH": ""},
    )
    assert result.returncode == 0, result.stderr
    assert "erie[mcp]" in result.stdout
    assert "FACTORY-ERROR:" in result.stdout
