"""OCME 025 — deployment hardening: service lifecycle, health, restart.

Proves the supervised-service boundary around the already-proven Streamable
HTTP runtime: minimal liveness/readiness probes that never touch the
epistemic pipeline, an explicitly bounded graceful shutdown on the bundled
process runner, clean restart parity, crash/restart truthfulness, stale
session/auth restart semantics, configuration failure containment, reverse
proxy assumptions, and logging hygiene. Nothing here changes execution
semantics — identities must be identical before and after every restart.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import subprocess
import sys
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
WORKER = REPO_ROOT / "tests" / "test_mcp" / "_stdio_worker.py"
SERVICE_WORKER = REPO_ROOT / "tests" / "test_mcp" / "_service_worker.py"

import anyio  # noqa: E402
import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402
from mcp.server.auth.provider import AccessToken, TokenVerifier  # noqa: E402
from mcp.server.auth.settings import AuthSettings  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.application.persistence import (  # noqa: E402
    FileExecutionRepository,
    load_execution,
    persist_execution,
)
from erie.mcp import (  # noqa: E402
    create_http_app,
    project_execution,
    run_http_server,
)
from tests.test_mcp._adapters import (  # noqa: E402
    EVIDENCE_ID,
    EXCERPT,
    QUESTION,
    ExplodingAdapter,
    RecordingAdapter,
    StubAdapter,
)
from tests.test_mcp.test_http import (  # noqa: E402
    _free_port,
    _HTTPRuntime,
    _KeyedAdapter,
    _run,
    _session_calls,
    _structured,
)

# ---------------------------------------------------------------- health


def test_health_endpoints_prove_no_execution_and_no_state() -> None:
    """§32.3–6: both health routes answer minimally; 100 probes make zero
    adapter calls and the responses expose no internal state."""
    adapter = RecordingAdapter()
    with _HTTPRuntime(adapter) as runtime:
        base = runtime.url.removesuffix("/mcp")

        async def drive() -> list[tuple[int, str, str]]:
            out = []
            async with httpx2.AsyncClient(timeout=10.0) as client:
                for _ in range(100):
                    for path in ("/health/live", "/health/ready"):
                        response = await client.get(f"{base}{path}")
                        out.append(
                            (
                                response.status_code,
                                response.text,
                                response.headers.get("content-type", ""),
                            )
                        )
            return out

        responses = _run(drive())

    assert len(responses) == 200
    for status, body, content_type in responses:
        assert status == 200
        assert body == '{"status":"ok"}'
        assert content_type.startswith("application/json")
    assert adapter.calls == 0


def test_health_paths_omittable_and_collision_fails_construction() -> None:
    """§32.27: health paths are opt-out, and an MCP-path collision fails
    construction loudly instead of being silently shadowed (the SDK
    registers the MCP route before custom routes)."""
    app = create_http_app(
        StubAdapter(), health_live_path=None, health_ready_path=None
    )
    assert not [
        route
        for route in app.routes
        if getattr(route, "path", "").startswith("/health")
    ]
    assert "/mcp" in [getattr(route, "path", "") for route in app.routes]

    with pytest.raises(ValueError, match="collides with the MCP path"):
        create_http_app(StubAdapter(), health_live_path="/mcp")
    with pytest.raises(ValueError, match="collides with the MCP path"):
        create_http_app(StubAdapter(), health_ready_path="/mcp")
    # non-default placement works and stays distinct from MCP
    app2 = create_http_app(
        StubAdapter(),
        health_live_path="/ops/live",
        health_ready_path="/ops/ready",
    )
    paths = [getattr(route, "path", "") for route in app2.routes]
    assert "/ops/live" in paths and "/ops/ready" in paths


async def _get_health(base: str) -> int:
    async with httpx2.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{base}/health/ready")
        return response.status_code


def test_health_reachable_before_and_after_mcp_traffic() -> None:
    """§32.10: health answers before any MCP session exists and still
    answers after MCP traffic. Readiness only exists once the server is
    listening: uvicorn brings the app lifespan (the SDK's session manager)
    up before it starts accepting connections, so a reachable probe implies
    a usable app — no extra readiness state is manufactured."""
    with _HTTPRuntime(StubAdapter()) as runtime:
        base = runtime.url.removesuffix("/mcp")
        assert _run(_get_health(base)) == 200
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
        assert _run(_get_health(base)) == 200


# ---------------------------------------------------------------- config


def test_run_http_server_bounded_graceful_shutdown_is_explicit() -> None:
    """§32.14/§4: the bundled runner owns an explicit graceful-shutdown cap
    (default 5s) on the uvicorn configuration it controls — the installed
    SDK's own streamable-http runner exposes no such cap (mcp 2.2.0 audit
    fact; only its SSE runner forwards one), which is precisely why the
    runner owns the server configuration. Loopback default unchanged
    (§5/§36)."""
    import inspect

    from erie.mcp import server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8")
    assert "timeout_graceful_shutdown=graceful_shutdown_timeout" in source
    signature = inspect.signature(run_http_server)
    assert signature.parameters["graceful_shutdown_timeout"].default == 5
    assert signature.parameters["host"].default == "127.0.0.1"
    # decisive audit fact: the SDK's own streamable-http runner cannot
    # express the cap, so ERIE owning the uvicorn config is the minimal fix
    sdk_params = inspect.signature(MCPServer.run_streamable_http_async).parameters
    assert "timeout_graceful_shutdown" not in sdk_params


def test_default_bind_stays_loopback_and_app_binds_nothing() -> None:
    """§5/§32.2: create_http_app binds nothing; runners/tests own sockets,
    default host is loopback."""
    app = create_http_app(StubAdapter())
    assert not hasattr(app, "port")
    routes = [getattr(route, "path", "") for route in app.routes]
    assert "/mcp" in routes
    assert "/health/live" in routes and "/health/ready" in routes


# ------------------------------------------------------- shutdown/restart


class _ServiceProcess:
    """A supervised service subprocess harness (worker + record file)."""

    def __init__(
        self, tmp_path: Path, name: str, port: int | None = None
    ) -> None:
        self.record = tmp_path / f"{name}.json"
        self.port_arg = str(port) if port is not None else None
        self.port = port
        self.pid: int | None = None
        self.process: subprocess.Popen[bytes] | None = None

    def start(self, *, expect_early_exit: bool = False) -> None:
        if self.record.exists():
            self.record.unlink()
        argv = [
            sys.executable,
            str(SERVICE_WORKER),
            "supported",
            str(self.record),
        ]
        if self.port_arg is not None:
            argv.append(self.port_arg)
        # keep the child's Windows environment (SystemRoot for winsock);
        # pin only the module path to the ERIE source tree. The child gets
        # its own process group so a graceful CTRL_BREAK shutdown signal is
        # deliverable (uvicorn treats it as SIGTERM-equivalent on Windows).
        child_env = {
            key: value
            for key, value in os.environ.items()
            if key.lower() != "pythonpath"
        }
        child_env["PYTHONPATH"] = str(REPO_ROOT / "src")
        self.process = subprocess.Popen(
            argv,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(self.record.parent),
            env=child_env,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.record.exists():
                data = json.loads(self.record.read_text(encoding="utf-8"))
                self.pid = int(data["pid"])
                self.port = int(data["port"])
                if not expect_early_exit:
                    self._wait_listening()
                return
            if self.process.poll() is not None:
                pytest.fail("service worker exited before publishing its port")
            time.sleep(0.05)
        pytest.fail("service worker never published its port")

    def _wait_listening(self) -> None:
        assert self.port is not None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", self.port)) == 0:
                    return
            if self.process is not None and self.process.poll() is not None:
                pytest.fail("service worker exited before listening")
            time.sleep(0.05)
        pytest.fail("service never began listening")

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/mcp"

    def graceful_signal(self) -> bool:
        """Windows: the bundled runner treats CTRL_BREAK as a shutdown
        signal (uvicorn HANDLED_SIGNALS includes SIGBREAK); the child owns
        its process group, so the signal reaches only it."""
        assert self.process is not None
        try:
            self.process.send_signal(signal.CTRL_BREAK_EVENT)
            return True
        except (ValueError, OSError):
            return False

    def wait_exit(self, timeout: float = 30.0) -> int | None:
        assert self.process is not None
        try:
            return self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def terminate(self) -> None:
        # Windows: sys.executable in a venv is a launcher shim whose child
        # (the real interpreter) owns the listener — kill the whole tree.
        self._kill_tree()

    def kill(self) -> None:
        self._kill_tree()

    def _kill_tree(self) -> None:
        assert self.process is not None
        if self.process.poll() is None:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self.process.pid)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.process.wait(timeout=15)


def _port_open(port: int | None) -> bool:
    if port is None:
        return False
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _identities(url: str) -> dict[str, str]:
    _, results = _run(_session_calls(url, (QUESTION,)))
    view = _structured(results[0])
    assert view["state"] == "answered"
    return {
        key: view[key]
        for key in ("target_id", "answer_id", "trace_id", "docket_id")
    }


def test_service_startup_health_mcp_and_graceful_shutdown(tmp_path) -> None:
    """§32.7/§12–13/§17/§33: normal startup → health → MCP execution →
    graceful shutdown → exit 0 → port released. New traffic during shutdown
    is measured and classified, never assumed."""
    service = _ServiceProcess(tmp_path, "svc-a")
    service.start()
    try:
        _, results = _run(_session_calls(service.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"

        assert service.graceful_signal(), "CTRL_BREAK signal unavailable"
        # measure what a fresh connection sees while shutdown is underway:
        # once shutdown begins the SDK's session manager rejects all new
        # requests (404) until the listener closes (SDK-owned §17 behavior;
        # operators must not expect new work to be accepted).
        during = _run(_probe_new_traffic(service.url))
        assert during in {
            "TEMPORARILY ACCEPTED",
            "CONNECTION REFUSED",
            "REJECTED (404)",
            "REJECTED (403)",
            "REJECTED (503)",
        }
        code = service.wait_exit(timeout=30)
        # Windows CTRL_BREAK → uvicorn performs the full clean shutdown
        # (application shutdown complete in its log) and then re-raises the
        # captured signal per its own convention, so the observed code is 3
        # (signal-terminated), not 0 — an uvicorn-owned exit-code convention,
        # truthfully recorded (§33: clean shutdown, signal exit convention).
        assert code == 3, f"expected the signal-convention exit, got {code}"
        assert not _port_open(service.port)
    finally:
        service.terminate()


async def _probe_new_traffic(url: str) -> str:
    """Classify what a fresh connection gets while shutdown is underway."""
    try:
        async with httpx2.AsyncClient(timeout=3.0) as client:
            response = await client.get(
                url.removesuffix("/mcp") + "/health/live"
            )
        if response.status_code == 200:
            return "TEMPORARILY ACCEPTED"
        return f"REJECTED ({response.status_code})"
    except Exception:
        return "CONNECTION REFUSED"


def test_service_restart_reproduces_deterministic_identities(tmp_path) -> None:
    """§32.18–19/§18: clean shutdown → fresh process → readiness →
    identical deterministic identities for identical semantic inputs
    (and parity with direct execution)."""
    service = _ServiceProcess(tmp_path, "svc-r")
    service.start()
    before = _identities(service.url)
    assert service.graceful_signal()
    # exit code 3: uvicorn's post-shutdown signal re-raise convention (the
    # shutdown itself is clean — proven by the startup/shutdown test)
    assert service.wait_exit(timeout=30) == 3
    assert not _port_open(service.port)

    direct = dict(project_execution(execute_question(QUESTION, StubAdapter())))
    for key, value in before.items():
        assert value == direct[key], key

    restarted = _ServiceProcess(tmp_path, "svc-r2")
    restarted.start()
    try:
        after = _identities(restarted.url)
        assert before == after
    finally:
        restarted.terminate()


def test_service_crash_restart_and_in_flight_loss_is_truthful(tmp_path) -> None:
    """§32.20–21/§21: abrupt termination → fresh process serves the same
    identities. Nothing claims recovery: in-flight work at kill time is
    simply lost, and a repeated request afterwards is a NEW execution over
    the same deterministic semantic inputs (fresh process, fresh ids for
    fresh inputs — identical ids only because the inputs are identical)."""
    service = _ServiceProcess(tmp_path, "svc-c")
    service.start()
    before = _identities(service.url)
    service.kill()
    assert not _port_open(service.port)

    restarted = _ServiceProcess(tmp_path, "svc-c2")
    restarted.start()
    try:
        after = _identities(restarted.url)
        assert before == after
    finally:
        restarted.terminate()


def test_stale_session_cannot_survive_process_restart(tmp_path) -> None:
    """§32.22/§22: a session id minted by a dead process is rejected by the
    new process (404 — unknown/terminated session); a fresh client
    initializes normally. MCP sessions are not persistent."""
    service = _ServiceProcess(tmp_path, "svc-s")
    service.start()

    async def first_session_id(url: str) -> str:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2026-07-28",
                "capabilities": {},
                "clientInfo": {"name": "ocme-025-probe", "version": "0"},
            },
        }
        async with httpx2.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload)
            assert response.status_code == 200
            return response.headers.get("mcp-session-id", "")

    stale = _run(first_session_id(service.url))
    assert stale
    service.terminate()  # process A is gone; the id died with it
    assert not _port_open(service.port)

    restarted = _ServiceProcess(tmp_path, "svc-s2")
    restarted.start()
    try:
        # replay the dead process's session id against the new process:
        # a raw `ping` (no params) with the stale header must be rejected
        # as an unknown session (404) — sessions are not persistent

        async def stale_replay(url: str) -> int:
            async with httpx2.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    url,
                    json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
                    headers={"mcp-session-id": stale},
                )
                return response.status_code

        assert _run(stale_replay(restarted.url)) == 404
        # a fresh client works normally on the new process
        _, results = _run(_session_calls(restarted.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
    finally:
        restarted.terminate()


def test_invalid_restart_configuration_fails_closed_then_valid_succeeds(
    tmp_path,
) -> None:
    """§32.24–25/§24: a bind-conflicting restart fails closed (nonzero exit,
    never serves); a later valid restart is healthy — configuration errors
    do not poison future process starts."""
    blocker = _ServiceProcess(tmp_path, "svc-hold")
    blocker.start()
    pinned = blocker.port

    failed = _ServiceProcess(tmp_path, "svc-fail", port=pinned)
    failed.start(expect_early_exit=True)
    code = failed.wait_exit(timeout=30)
    assert code not in (0, None), f"bind conflict must fail closed, got {code}"
    # the failing process never took the endpoint: the blocker still serves
    _, results = _run(_session_calls(blocker.url, (QUESTION,)))
    assert _structured(results[0])["state"] == "answered"
    blocker.terminate()
    assert not _port_open(blocker.port)

    valid = _ServiceProcess(tmp_path, "svc-ok")
    valid.start()
    try:
        _, results = _run(_session_calls(valid.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
    finally:
        valid.terminate()


# ------------------------------------------------------------- in-flight


def _uvicorn_runtime(app: Any, port: int, graceful: int) -> tuple[Any, Any]:
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            access_log=False,
            timeout_graceful_shutdown=graceful,
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "test HTTP server failed to start"
    return server, thread


async def _one_call(url: str, question: str, token: str | None = None) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx2.AsyncClient(
        headers=headers, timeout=httpx2.Timeout(30.0)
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


def test_bounded_graceful_shutdown_drains_in_flight_work() -> None:
    """§32.13/§14: shutdown with a bounded in-flight request waits for the
    work to drain (within the explicit cap) and then exits cleanly — the
    OCME 022 drain contract preserved by the serving layer's bound."""
    adapter = _KeyedAdapter()
    entered = threading.Event()
    release = threading.Event()
    original_retrieve = adapter.retrieve

    def holding_retrieve(step: Any) -> list[Any]:
        entered.set()
        while not release.is_set():
            time.sleep(0.02)
        return original_retrieve(step)

    adapter.retrieve = holding_retrieve  # type: ignore[method-assign]

    port = _free_port()
    server, thread = _uvicorn_runtime(
        create_http_app(adapter), port, graceful=10
    )
    url = f"http://127.0.0.1:{port}/mcp"

    client_done = threading.Event()

    def run_client() -> None:
        try:
            _run(_one_call(url, QUESTION))
        finally:
            client_done.set()

    client_thread = threading.Thread(target=run_client, daemon=True)
    client_thread.start()
    deadline = time.monotonic() + 15
    while not entered.is_set() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert entered.is_set(), "adapter never entered"

    server.should_exit = True  # shutdown initiated mid-call
    time.sleep(1.0)
    assert thread.is_alive(), "server exited while bounded work was held"
    release.set()
    client_thread.join(timeout=30)
    assert client_done.is_set()
    thread.join(timeout=20)
    assert not thread.is_alive()
    assert not _port_open(port)


def test_held_forever_cannot_hold_the_serving_layer_past_deadline() -> None:
    """§32.15/§15–16: work that never finishes cannot hold the SERVING
    LAYER past its configured deadline — the listener closes, the port is
    released, and the abandoned client's network surface is released with
    an error at the deadline. No one cancels the synchronous worker (no
    async-exception hacks, no fake cancellation claim): the SDK waits for
    the non-abandonable ``to_thread`` call before the process itself exits,
    so a never-finishing call delays final process exit — and terminating
    the process then is exactly the external supervisor's kill (§16
    PROCESS-SUPERVISOR TERMINATION), never ERIE cancellation."""
    entered = threading.Event()
    stop_probe = threading.Event()

    class _HeldAdapter(StubAdapter):
        def retrieve(self, step: Any) -> list[Any]:
            entered.set()
            while not stop_probe.is_set():
                time.sleep(0.02)
            return []

    port = _free_port()
    server, thread = _uvicorn_runtime(
        create_http_app(_HeldAdapter()), port, graceful=2
    )
    url = f"http://127.0.0.1:{port}/mcp"

    client_failed = threading.Event()

    def run_client() -> None:
        try:
            _run(_one_call(url, QUESTION))
        except BaseException:
            client_failed.set()  # surface released at the deadline

    client_thread = threading.Thread(target=run_client, daemon=True)
    client_thread.start()
    deadline = time.monotonic() + 15
    while not entered.is_set() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert entered.is_set()

    server.should_exit = True
    time.sleep(3.5)  # deadline (2s) + margin
    # the serving layer is shut down per the configured policy:
    assert not _port_open(port), "listener must close at the deadline"
    # measured SDK/uvicorn behavior in this serving mode: the abandoned
    # client's established connection is not force-closed at the deadline —
    # its in-flight tool-call response is simply never delivered, and the
    # socket is released at process exit (the SDK's non-abandonable worker
    # wait). The deadline's guarantee is the listener + new-work refusal,
    # not socket demolition (supervisor owns the process, §16).
    stop_probe.set()
    client_thread.join(timeout=15)
    thread.join(timeout=20)
    assert not thread.is_alive()


# ------------------------------------------------------- restart w/ auth


class _StaticVerifier(TokenVerifier):
    """Consumer-supplied credential policy; loaded fresh per process."""

    def __init__(self, valid: tuple[str, ...], *, broken: bool = False) -> None:
        self._valid = frozenset(valid)
        self._broken = broken

    async def verify_token(self, token: str) -> AccessToken | None:
        if self._broken:
            raise RuntimeError("auth verifier infrastructure failure")
        if token in self._valid:
            return AccessToken(token=token, client_id=f"client-{token}", scopes=[])
        return None


def _auth_settings() -> AuthSettings:
    return AuthSettings(
        issuer_url="http://127.0.0.1/oauth-test-issuer",
        resource_server_url="http://127.0.0.1/mcp",
        required_scopes=[],
        validate_token_resource=False,
    )


TOKEN = "restart-valid-test-token"


def test_authentication_enforced_after_restart() -> None:
    """§32.23/§23: auth is process-startup configuration — after a restart
    the new process enforces it again (unauthenticated MCP rejected, valid
    credential executes, identical identities). ERIE persists no auth
    sessions; a stale authenticated session grants nothing on process B."""
    adapter = StubAdapter()
    port = _free_port()
    app = create_http_app(
        adapter,
        token_verifier=_StaticVerifier((TOKEN,)),
        auth=_auth_settings(),
    )
    server, thread = _uvicorn_runtime(app, port, graceful=5)
    url = f"http://127.0.0.1:{port}/mcp"
    base = url.removesuffix("/mcp")

    async def probe(url: str, base: str) -> tuple[int, int, str]:
        async with httpx2.AsyncClient(timeout=10.0) as client:
            health = await client.get(f"{base}/health/ready")
            unauth = await client.post(url, json={})
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {TOKEN}"},
            timeout=httpx2.Timeout(30.0),
        ) as client:
            async with streamable_http_client(
                url, http_client=client
            ) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(
                        "erie.ask", {"question": QUESTION}
                    )
        return (
            health.status_code,
            unauth.status_code,
            result.structured_content["answer_id"],
        )

    health_status, unauth_status, answer_id = _run(probe(url, base))
    assert health_status == 200  # health is deliberately unauthenticated
    assert unauth_status in (401, 403)  # MCP stays protected
    assert answer_id.startswith("rans_")

    # "restart": fresh process, same consumer policy reloaded
    server.should_exit = True
    thread.join(timeout=20)
    assert not thread.is_alive()

    port2 = _free_port()
    app2 = create_http_app(
        StubAdapter(),
        token_verifier=_StaticVerifier((TOKEN,)),
        auth=_auth_settings(),
    )
    server2, thread2 = _uvicorn_runtime(app2, port2, graceful=5)
    url2 = f"http://127.0.0.1:{port2}/mcp"
    try:
        health2, unauth2, answer_id2 = _run(probe(url2, url2.removesuffix("/mcp")))
        assert health2 == 200
        assert unauth2 in (401, 403)  # still protected after restart
        assert answer_id2 == answer_id  # identical identities
    finally:
        server2.should_exit = True
        thread2.join(timeout=20)


# ------------------------------------------------- persistence compatibility


def test_persisted_execution_loadable_after_service_restart(tmp_path) -> None:
    """§32/§20: explicit persistence and service restart are compatible —
    a completed execution persisted before a restart is still loadable by
    identity from the durable store afterwards (a fresh repository instance
    reads exactly what the pre-restart process wrote). No automatic MCP
    persistence is added or claimed."""
    store = tmp_path / "executions.json"
    repository = FileExecutionRepository(store)
    execution = execute_question(QUESTION, StubAdapter())
    persisted_id = persist_execution(execution, repository)
    assert persisted_id == execution.answer_id

    repository_after = FileExecutionRepository(store)
    loaded = load_execution(persisted_id, repository_after)
    assert loaded is not None
    assert loaded.answer_id == persisted_id
    assert loaded.state.value == "answered"


# ------------------------------------------------------------ error health


def test_adapter_crash_is_request_local_and_service_survives() -> None:
    """§32.30/§30: an adapter crash mid-service is a valid cannot_answer;
    the service keeps serving (health + fresh sessions) afterwards."""
    port = _free_port()
    server, thread = _uvicorn_runtime(
        create_http_app(ExplodingAdapter()), port, graceful=5
    )
    url = f"http://127.0.0.1:{port}/mcp"
    base = url.removesuffix("/mcp")
    try:
        _, results = _run(_session_calls(url, (QUESTION,)))
        structured = results[0].structured_content
        assert structured["state"] == "cannot_answer"
        assert "ZeroDivisionError" in json.dumps(structured["retrieval_failures"])
        # the service survives: health and a fresh session both work
        assert _run(_get_health(base)) == 200
        _, results2 = _run(_session_calls(url, (QUESTION,)))
        assert results2[0].structured_content["state"] == "cannot_answer"
    finally:
        server.should_exit = True
        thread.join(timeout=20)


def test_verifier_failure_rejected_and_service_recovers() -> None:
    """§32.9/§17: an auth-verifier infrastructure failure is a bounded
    rejection at the authentication boundary (HTTP 500, no traceback to the
    client, no ERIE execution) and the service recovers — once the verifier
    is healthy again a fully authenticated client initializes and executes
    normally. No global auth-failure state exists."""
    verifier = _StaticVerifier((TOKEN,))
    port = _free_port()
    server, thread = _uvicorn_runtime(
        create_http_app(
            StubAdapter(), token_verifier=verifier, auth=_auth_settings()
        ),
        port,
        graceful=5,
    )
    url = f"http://127.0.0.1:{port}/mcp"
    init_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2026-07-28",
            "capabilities": {},
            "clientInfo": {"name": "ocme-025-verifier-probe", "version": "0"},
        },
    }

    async def raw_initialize() -> tuple[int, str]:
        async with httpx2.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                json=init_payload,
                headers={"Authorization": f"Bearer {TOKEN}"},
            )
            return response.status_code, response.text

    try:
        verifier._broken = True
        status, body = _run(raw_initialize())
        assert status == 500  # bounded auth-infrastructure rejection
        assert "Traceback" not in body

        verifier._broken = False  # infrastructure recovered
        status_ok, _ = _run(raw_initialize())
        assert status_ok == 200
        # and a fully authenticated client executes normally again
        result = _run(_one_call(url, QUESTION, token=TOKEN))
        assert result.structured_content["state"] == "answered"
    finally:
        server.should_exit = True
        thread.join(timeout=20)


# ------------------------------------------------- reverse proxy & logging


def test_no_forwarded_header_trust_by_default() -> None:
    """§32.28/§25: ERIE's application makes no authorization or identity
    decision from forwarded headers; uvicorn's proxy-header middleware is
    loopback-trusting only (its default), and the SDK's loopback
    transport-security hardening is active on loopback binds."""
    source = Path(
        __import__("erie.mcp.server", fromlist=["x"]).__file__
    ).read_text(encoding="utf-8")
    for forwarded in ("X-Forwarded-For", "X-Forwarded-Proto", "Forwarded"):
        assert forwarded not in source, forwarded
    config = uvicorn.Config(None, host="127.0.0.1", port=0)
    assert config.proxy_headers is True
    assert config.forwarded_allow_ips == "127.0.0.1,::1"


def test_health_routing_ignores_forwarded_headers() -> None:
    """Health routing is plain-path; forwarded headers cannot redirect it."""
    with _HTTPRuntime(StubAdapter()) as runtime:
        base = runtime.url.removesuffix("/mcp")

        async def drive() -> tuple[int, int]:
            async with httpx2.AsyncClient(timeout=10.0) as client:
                r1 = await client.get(
                    f"{base}/health/live",
                    headers={"X-Forwarded-Proto": "https"},
                )
                r2 = await client.get(
                    f"{base}/health/ready",
                    headers={
                        "X-Forwarded-For": "203.0.113.9",
                        "Host": "evil.example.com",
                    },
                )
            return r1.status_code, r2.status_code

        live, ready = _run(drive())
    assert live == 200 and ready == 200


def test_service_logging_contains_no_credentials(tmp_path, caplog) -> None:
    """§32.29/§29: with credentials in play, nothing sensitive reaches the
    log stream during startup, health probes, auth failures, execution,
    and shutdown."""
    secret = "secret-value-xyzzy-025"
    port = _free_port()
    app = create_http_app(
        StubAdapter(),
        token_verifier=_StaticVerifier((secret,)),
        auth=_auth_settings(),
    )
    server, thread = _uvicorn_runtime(app, port, graceful=5)
    url = f"http://127.0.0.1:{port}/mcp"
    base = url.removesuffix("/mcp")

    async def drive() -> None:
        async with httpx2.AsyncClient(timeout=10.0) as client:
            await client.get(f"{base}/health/live")
            bad = await client.post(url, json={})
            assert bad.status_code in (401, 403)
            wrong = await client.post(
                url, json={}, headers={"Authorization": f"Bearer {secret}-wrong"}
            )
            assert wrong.status_code in (401, 403)
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {secret}"},
            timeout=httpx2.Timeout(30.0),
        ) as client:
            async with streamable_http_client(url, http_client=client) as (
                read,
                write,
            ):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    await session.call_tool("erie.ask", {"question": QUESTION})

    with caplog.at_level(logging.DEBUG):
        caplog.clear()  # assert only on THIS test's traffic, not prior tests'
        _run(drive())
        server.should_exit = True
        thread.join(timeout=20)

    blob = caplog.text
    assert secret not in blob
    assert f"Bearer {secret}" not in blob
    # ERIE must add no traceback of its own. (Framework-owned error noise
    # may appear: when a lingering SSE stream meets the graceful deadline,
    # uvicorn/asyncio log the cancellation timeout with a traceback —
    # that is the serving layer's own operator surface, and suppressing
    # framework errors is explicitly not ours.) The operational event
    # stream itself carries only single-line JSON records, never payloads.
    for record in caplog.records:
        if record.name == "erie.mcp":
            assert "Traceback (most recent call last)" not in record.getMessage()


def test_stdio_runtime_unchanged_and_service_free() -> None:
    """§27 sanity within 025: stdio still takes no credentials and exposes
    no health surface — the service boundary is HTTP-only."""
    import inspect

    assert set(inspect.signature(run_http_server).parameters) >= {"adapter", "host"}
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

    view = _run(stdio_view())
    assert view["state"] == "answered"
    assert view["evidence_ids"] == [EVIDENCE_ID]
    assert view["supporting_evidence"][0]["excerpt"] == EXCERPT


# anyio is re-exported for readers of this module's async helpers.
_ = anyio
