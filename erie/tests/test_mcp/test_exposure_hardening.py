"""OCME 028 — production exposure hardening: TLS, proxy trust, public bind.

Proves the exposure boundary around the already-proven runtime. Target
boundary: untrusted network → TLS/reverse-proxy boundary → trusted local hop
→ ERIE HTTP service. Nothing here changes execution semantics; these pins
establish that (a) no caller-controlled forwarded or Host header can alter
authentication, execution, or deterministic identities, (b) proxy-header
rewriting affects only observable serving metadata, never security decisions
or epistemic state, and (c) ERIE's default bind stays loopback with
exposure classified as a deliberate, documented consumer decision.
"""

from __future__ import annotations

import inspect
import threading
import time
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip(
    "mcp.server.mcpserver",
    reason="official mcp 2.x SDK not installed (erie[mcp])",
)

REPO_ROOT = Path(__file__).resolve().parents[2]

import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from erie.mcp import create_http_app, run_http_server  # noqa: E402
from tests.test_mcp._adapters import (  # noqa: E402
    EVIDENCE_ID,
    EXCERPT,
    QUESTION,
    RecordingAdapter,
)
from tests.test_mcp.test_http import (  # noqa: E402
    _free_port,
    _run,
    _session_calls,
    _structured,
)
from tests.test_mcp.test_http_auth import (  # noqa: E402
    TOKEN_A,
    TOKEN_INVALID,
    _auth_settings,
    _StaticVerifier,
)

# ------------------------------------------------- exposure-surface pins


def test_runner_passes_no_proxy_or_tls_configuration() -> None:
    """§1: ERIE's runner passes no proxy-header, trusted-proxy, root-path,
    or TLS configuration — the serving stack's exposure defaults apply
    unchanged, and ERIE's default bind is loopback."""
    source = Path(
        inspect.getsourcefile(run_http_server) or ""
    ).read_text(encoding="utf-8")
    assert "uvicorn.Config(" in source
    assert "proxy_headers" not in source
    assert "forwarded_allow_ips" not in source
    assert "root_path" not in source
    assert "ssl_" not in source
    parameters = inspect.signature(run_http_server).parameters
    assert parameters["host"].default == "127.0.0.1"


def test_installed_uvicorn_defaults_proxy_headers_on_loopback_trust() -> None:
    """§8, measured on the installed serving stack (uvicorn 0.54.0):
    proxy-header parsing is ON by default and the default trusted proxy
    set is loopback ('127.0.0.1,::1', overridable by the FORWARDED_ALLOW_IPS
    environment variable — a uvicorn-owned layer). ERIE passes neither
    value, so these defaults govern ERIE's runner until a consumer passes
    its own uvicorn Config."""
    config = uvicorn.Config(
        app=None,  # type: ignore[arg-type]  # defaults probe: app never served
        host="127.0.0.1", port=8000,
        log_level="warning", timeout_graceful_shutdown=5,
    )
    assert config.proxy_headers is True
    assert config.forwarded_allow_ips in ("127.0.0.1,::1", ["127.0.0.1", "::1"])
    assert config.ssl_certfile is None and config.ssl_keyfile is None
    # the middleware is applied by uvicorn precisely when proxy_headers is on
    source = Path(inspect.getsourcefile(uvicorn.Config) or "").read_text(
        encoding="utf-8"
    )
    assert "ProxyHeadersMiddleware(self.loaded_app," in source
    assert 'os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1,::1")' in source


# ------------------------------------------------ runtime + matrix rig


class _ExposureRuntime:
    """One real loopback uvicorn server around an (optionally authed) ERIE
    app, with the adapter's call log retained for principal-source checks."""

    def __init__(
        self,
        adapter: Any,
        *,
        authenticated: bool = False,
    ) -> None:
        if authenticated:
            self.app = create_http_app(
                adapter,
                token_verifier=_StaticVerifier((TOKEN_A,)),
                auth=_auth_settings(),
            )
        else:
            self.app = create_http_app(adapter)
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}/mcp"
        self.base = f"http://127.0.0.1:{self.port}"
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

    def __enter__(self) -> "_ExposureRuntime":
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self._server.started:
            raise RuntimeError("loopback exposure runtime failed to start")
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)


def _raw_post(
    url: str,
    authorization: str | None,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, str, dict[str, str]]:
    """One raw JSON-RPC initialize POST with a chosen Authorization value
    plus arbitrary hostile headers."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2026-07-28",
            "capabilities": {},
            "clientInfo": {"name": "ocme-028-probe", "version": "0"},
        },
    }

    async def drive() -> tuple[int, str, dict[str, str]]:
        headers: dict[str, str] = {}
        if authorization:
            headers["Authorization"] = authorization
        headers.update(extra_headers or {})
        async with httpx2.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            status: int = response.status_code
            body: str = response.text
            response_headers: dict[str, str] = {
                k.lower(): v for k, v in response.headers.items()
            }
            return status, body, response_headers

    result: tuple[int, str, dict[str, str]] = _run(drive())
    return result


async def _raw_get(url: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
    async with httpx2.AsyncClient(timeout=10.0, headers=headers or {}) as client:
        response = await client.get(url)
        return response.status_code, response.text


def _identities(url: str) -> dict[str, str]:
    _, results = _run(_session_calls(url, (QUESTION,)))
    view = _structured(results[0])
    assert view["state"] == "answered"
    return {
        key: view[key]
        for key in ("target_id", "answer_id", "trace_id", "docket_id")
    }


def _call_with_client(
    url: str,
    token: str | None,
    question: str,
    extra_headers: dict[str, str] | None = None,
) -> Any:
    """Full SDK MCP call with optional bearer and hostile headers."""

    async def drive() -> Any:  # noqa: ANN401
        headers: dict[str, str] = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if extra_headers:
            headers.update(extra_headers)
        async with httpx2.AsyncClient(
            headers=headers, timeout=httpx2.Timeout(60.0)
        ) as client:
            async with streamable_http_client(url, http_client=client) as (
                read,
                write,
            ):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.call_tool(
                        "erie.ask", {"question": question}
                    )

    return _run(drive())


SPOOF_MATRIX = [
    {"X-Forwarded-For": "127.0.0.1"},
    {"X-Forwarded-For": "attacker.example"},
    {"X-Forwarded-Proto": "https"},
    {"Forwarded": "for=127.0.0.1;proto=https"},
    {
        "X-Forwarded-For": "attacker.example",
        "X-Forwarded-Proto": "https",
        "Forwarded": "for=127.0.0.1;proto=https",
    },
]
# Host is classified separately: the MCP SDK's transport-security layer
# (DNS-rebinding protection, auto-enabled for loopback-host apps in mcp
# 2.2.0) rejects non-loopback Host values with 421 BEFORE authentication —
# a spoofed Host cannot even reach the bearer check, so it can never
# authenticate. This is anti-rebinding for browsers, NOT a bind-exposure
# control (a remote client can trivially send Host: 127.0.0.1).
HOST_SPOOF = {"Host": "trusted.example"}

_IDENTITY_KEYS = ("target_id", "answer_id", "trace_id", "docket_id")


# ------------------------------------------------ attack matrix


@pytest.mark.parametrize("extra", SPOOF_MATRIX, ids=lambda h: ",".join(h))
def test_spoofed_forwarded_headers_cannot_authenticate(
    extra: dict[str, str],
) -> None:
    """§10, core invariant: no forwarded-header combination can bypass
    bearer authentication — without the right credential the boundary
    rejects every request regardless of what identity the headers claim
    (and regardless of whether the direct peer is a trusted proxy
    address, which would let uvicorn rewrite request.client)."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        for header_set in (
            extra,
            {**extra, "X-Forwarded-For": "127.0.0.1"},
        ):
            status, body, _ = _raw_post(runtime.url, None, header_set)
            assert status == 401, (header_set, status, body[:120])
            assert "invalid_token" in body
            status, body, _ = _raw_post(
                runtime.url, f"Bearer {TOKEN_INVALID}", header_set
            )
            assert status == 401, (header_set, status, body[:120])
    assert adapter.calls == 0  # no execution entered through any path


def test_spoofed_host_rejected_by_sdk_transport_security() -> None:
    """§10/§HOST: a spoofed non-loopback Host is rejected 421 by the MCP
    SDK's DNS-rebinding protection before authentication — it can never
    authenticate, with or without a valid bearer, and no execution is
    entered (SDK-owned behavior, active on every ERIE HTTP app)."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        # without a credential: authentication rejects first (measured
        # layering — the SDK evaluates bearer auth before transport
        # security), so the spoofed Host still never authenticates
        status, body, _ = _raw_post(runtime.url, None, HOST_SPOOF)
        assert status == 401
        assert "invalid_token" in body
        # with a VALID credential: the spoofed Host is rejected 421 by the
        # SDK's transport security — rejected either way, execution never
        # entered
        status, body, _ = _raw_post(runtime.url, f"Bearer {TOKEN_A}", HOST_SPOOF)
        assert status == 421, (status, body[:120])
        assert "Invalid Host" in body
    assert adapter.calls == 0


def test_spoofed_origin_rejected_by_sdk_transport_security() -> None:
    """§10: a hostile Origin is rejected 403 by the SDK's transport
    security (absent Origin stays legal for same-origin clients) — another
    SDK-owned layer ERIE never touches and never consumes."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        # without a credential: 401 (auth evaluates before transport security)
        status, body, _ = _raw_post(
            runtime.url, None, {"Origin": "http://evil.example"}
        )
        assert status == 401
        # with a valid credential: hostile Origin rejected by the SDK's
        # transport security (403); absent Origin stays legal for
        # same-origin clients (SDK-owned rule, ERIE never consumes it)
        try:
            _call_with_client(
                runtime.url,
                TOKEN_A,
                QUESTION,
                extra_headers={"Origin": "http://evil.example"},
            )
            rejected = False
        except BaseException:  # noqa: BLE001 — SDK client sees the 403
            rejected = True
    assert rejected
    assert adapter.calls == 0


def test_valid_client_with_hostile_headers_executes_normally() -> None:
    """§10: hostile forwarded/Host headers do not disturb a properly
    authenticated client: full execution, identical evidence, and the
    deterministic identities are unchanged."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        baseline_call = _call_with_client(runtime.url, TOKEN_A, QUESTION)
        baseline = {
            key: _structured(baseline_call)[key] for key in _IDENTITY_KEYS
        }
        hostile = _call_with_client(
            runtime.url,
            TOKEN_A,
            QUESTION,
            extra_headers={
                "X-Forwarded-For": "attacker.example",
                "X-Forwarded-Proto": "https",
                "Forwarded": "for=127.0.0.1;proto=https",
            },
        )
    view = _structured(hostile)
    assert view["state"] == "answered"
    assert view["evidence_ids"] == [EVIDENCE_ID]
    assert view["supporting_evidence"][0]["excerpt"] == EXCERPT
    assert {key: view[key] for key in _IDENTITY_KEYS} == baseline
    assert adapter.calls == 2
    # the same valid client with a spoofed Host never reaches execution
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        try:
            _call_with_client(
                runtime.url, TOKEN_A, QUESTION, extra_headers=HOST_SPOOF
            )
            rejected = False
        except BaseException:  # noqa: BLE001 — SDK client sees the 421
            rejected = True
    assert rejected
    assert adapter.calls == 2  # unchanged by the rejected attempt


def test_identity_parity_under_full_header_variation() -> None:
    """§10/IDENTITY PARITY: unauthenticated loopback serving under the full
    spoofed-header set produces byte-identical deterministic identities to
    the plain baseline — network metadata never enters epistemic state."""
    with _ExposureRuntime(RecordingAdapter()) as plain:
        baseline = _identities(plain.url)
    with _ExposureRuntime(RecordingAdapter()) as runtime:
        varied = _call_with_client(
            runtime.url,
            None,
            QUESTION,
            extra_headers=SPOOF_MATRIX[-1],
        )
    view = _structured(varied)
    assert view["state"] == "answered"
    assert {key: view[key] for key in _IDENTITY_KEYS} == baseline


def test_health_routes_answer_with_hostile_headers() -> None:
    """§HEALTH: health probes remain unauthenticated constant responses
    under every hostile header set — spoofing neither unlocks nor alters
    them, and the adapter is never called."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        for extra in SPOOF_MATRIX:
            status, body = _run(_raw_get(f"{runtime.base}/health/ready", extra))
            assert (status, body) == (200, '{"status":"ok"}'), extra
    assert adapter.calls == 0


def test_erie_operational_events_ignore_spoofed_metadata() -> None:
    """§9/§REQUEST CORRELATION: ERIE's event vocabulary is built from the
    request's serving facts (route, status, duration, validated request
    id) — no forwarded/Host/client/scheme value is ever read into an
    event, and the middleware consumes no proxy metadata at all."""
    import erie.mcp.server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8")
    for forbidden in ("x-forwarded", "forwarded", "client\"", "scheme"):
        assert forbidden not in source.lower(), forbidden
    middleware_lines = "\n".join(
        line
        for line in source.splitlines()
        if "http.request_started" in line
        or "http.request_completed" in line
        or "mcp.request_completed" in line
    )
    assert middleware_lines, "event vocabulary must exist"
    for forbidden in ("forwarded", "scheme", "host"):
        assert forbidden not in middleware_lines.lower(), forbidden


def test_request_id_rule_unaffected_by_forwarded_headers() -> None:
    """§REQUEST CORRELATION: the x-request-id gate stays exactly the OCME
    026 rule — a hostile forwarded-header set neither relaxes nor replaces
    it (caller ids still echoed only when bounded and injection-safe,
    otherwise replaced by a generated id)."""
    with _ExposureRuntime(RecordingAdapter()) as runtime:

        async def drive(header_value: str) -> str:
            async with httpx2.AsyncClient(
                headers={
                    "x-request-id": header_value,
                    "X-Forwarded-For": "attacker.example",
                    "X-Forwarded-Proto": "https",
                },
                timeout=10.0,
            ) as client:
                response = await client.get(f"{runtime.base}/health/live")
                return str(response.headers.get("x-request-id"))

        malicious = _run(drive("bad id with spaces!"))
        benign = _run(drive("clean-id_1.ok"))
    assert malicious != "bad id with spaces!"
    assert len(malicious) == 32  # replaced by a generated uuid4().hex
    assert benign == "clean-id_1.ok"  # valid caller ids still preserved


def test_concurrent_hostile_clients_stay_isolated() -> None:
    """§CONCURRENT HOSTILE CLIENTS: one valid client and hostile clients
    share one server without leakage: the valid client executes normally,
    hostile clients are rejected, and the adapter count shows exactly the
    authorized work."""
    adapter = RecordingAdapter()
    with _ExposureRuntime(adapter, authenticated=True) as runtime:
        valid = _call_with_client(runtime.url, TOKEN_A, QUESTION)
        try:
            _call_with_client(runtime.url, None, QUESTION)
        except BaseException:  # noqa: BLE001 — expected SDK-client rejection
            pass
        _raw_post(
            runtime.url,
            None,
            {"X-Forwarded-For": "127.0.0.1", "X-Forwarded-Proto": "https"},
        )
        status, body = _run(_raw_get(f"{runtime.base}/health/ready"))
    view = _structured(valid)
    assert view["state"] == "answered"
    assert view["target_id"].startswith("target_")
    assert view["docket_id"].startswith("docket_")
    assert (status, body) == (200, '{"status":"ok"}')
    assert adapter.calls == 1  # exactly the authorized execution


# ------------------------------------------------ policy classification


def test_non_loopback_bind_is_permissive_documented_unsupported() -> None:
    """§3/§5/§UNSAFE-COMBINATION MATRIX: measured behavior — the runner
    accepts non-loopback binds mechanically (permissive), and the
    documented contract classifies every non-loopback combination without
    an authenticated trusted-TLS boundary as unsupported/unsafe. No
    runtime guard was added: the loopback default already prevents
    accidental exposure, and a refusal would break the proven
    create_http_app-equivalence and legitimate private-boundary
    deployments (§4 decision record)."""
    parameters = inspect.signature(run_http_server).parameters
    assert parameters["host"].default == "127.0.0.1"  # safe default kept
    runbook = (REPO_ROOT / "docs" / "operations.md").read_text(encoding="utf-8")
    assert "explicit exposure decision" in runbook
    assert "0.0.0.0" in runbook and "::" in runbook
    assert "unsupported" in runbook.lower()
    assert "does not make an untrusted-network deployment secure" in runbook
    # the SDK transport-security nuance is documented, not overstated:
    # loopback Host allowlisting is anti-DNS-rebinding, never a substitute
    # for bind/authentication decisions
    assert "DNS-rebinding" in runbook
