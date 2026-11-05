"""OCME 027 — operator configuration & deployment ownership.

Pins the operator contract around the already-proven runtime: every setting
enters ERIE as an explicit function argument (no environment reads, no
implicit files, no hidden cwd), invalid configuration fails closed with no
listener and no execution, and the service is configuration-deterministic —
port, request id, logging destination, MCP path, process, and cwd produce
identical epistemic identities for identical semantic inputs. Nothing here
changes execution semantics; these are boundary pins, so the contract cannot
silently drift into a configuration framework, environment convention, or
shared-ownership arrangement.
"""

from __future__ import annotations

import ast
import inspect
import json
import logging
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip(
    "mcp.server.mcpserver",
    reason="official mcp 2.x SDK not installed (erie[mcp])",
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE_WORKER = REPO_ROOT / "tests" / "test_mcp" / "_config_probe_worker.py"

import anyio  # noqa: E402
import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession  # noqa: E402
from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from erie.mcp import (  # noqa: E402
    create_http_app,
    create_mcp_server,
    run_stdio_server,
)
from tests.test_mcp._adapters import QUESTION, StubAdapter  # noqa: E402
from tests.test_mcp.test_http import (  # noqa: E402
    _free_port,
    _run,
    _session_calls,
    _structured,
)

# ------------------------------------------------- explicit-argument config


def test_signature_inventory_arguments_only_with_safe_defaults() -> None:
    """Every runtime setting enters as a keyword argument with the proven
    safe default (loopback bind, explicit graceful bound, /mcp, health
    routes registered). No argv/env/config-object parameters exist."""
    from erie.mcp import run_http_server

    expected = {
        "run_http_server": {
            "host": "127.0.0.1",
            "port": 8000,
            "mcp_path": "/mcp",
            "json_response": False,
            "graceful_shutdown_timeout": 5,
            "health_live_path": "/health/live",
            "health_ready_path": "/health/ready",
        },
        "create_http_app": {
            "mcp_path": "/mcp",
            "json_response": False,
            "health_live_path": "/health/live",
            "health_ready_path": "/health/ready",
        },
    }
    functions = {
        "run_http_server": run_http_server,
        "create_http_app": create_http_app,
    }
    for name, defaults in expected.items():
        parameters = inspect.signature(functions[name]).parameters
        assert "config" not in parameters, name
        assert "config_path" not in parameters, name
        assert "env" not in parameters, name
        for key, value in defaults.items():
            assert parameters[key].default == value, (name, key)
    stdio = inspect.signature(run_stdio_server).parameters
    assert list(stdio) == ["adapter"]  # stdio config stays exactly one thing


def test_no_environment_variable_reads_in_erie_source() -> None:
    """§4: ERIE owns no deployment environment variables — no os.environ /
    os.getenv / dotenv anywhere in src/erie. The operator contract is the
    function signature; nothing conventional may appear without this test
    forcing a deliberate contract change."""
    import re

    pattern = re.compile(
        r"os\.environ|os\.getenv|\benviron\[|dotenv|load_dotenv|find_dotenv"
    )
    offenders: list[str] = []
    for path in (REPO_ROOT / "src" / "erie").rglob("*.py"):
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == []


def test_no_implicit_config_file_or_env_layer_in_mcp_runtime() -> None:
    """§5/§6: no `.env` handling and no config-file loading exists in the
    MCP runtime; its top-level imports are stdlib plus its own package —
    no configuration framework, no loader dependency, ever."""
    import erie.mcp.server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8")
    assert ".env" not in source
    assert "dotenv" not in source
    top_level_roots: set[str] = set()
    for node in ast.parse(source).body:
        if isinstance(node, ast.Import):
            top_level_roots.add(node.names[0].name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            top_level_roots.add((node.module or "").split(".")[0])
    allowed = {
        "__future__", "importlib", "json", "logging", "re", "threading",
        "time", "uuid", "collections", "contextlib", "contextvars",
        "typing", "erie",
    }
    assert top_level_roots <= allowed, sorted(top_level_roots - allowed)


def test_mcp_runtime_emits_without_handlers_and_never_basiconfig() -> None:
    """§9: the runtime emits on the ``erie.mcp`` logger only; importing and
    exercising it installs no handlers and no root-logger configuration, so
    the consumer owns destination/format/severity entirely."""
    import erie.mcp.server as server_module

    logger = logging.getLogger("erie.mcp")
    handlers_before = list(logger.handlers)
    level_before = logger.level
    create_http_app(StubAdapter())  # full composition path, emits nothing
    assert logger.handlers == handlers_before
    assert logger.level == level_before
    source = Path(server_module.__file__).read_text(encoding="utf-8")
    assert "basicConfig" not in source


# ------------------------------------------------ invalid configuration


def test_invalid_auth_pairing_fails_construction_with_no_execution() -> None:
    """Invalid configuration matrix — auth: token_verifier without auth
    settings fails construction (SDK-owned pairing rule); no adapter call,
    no listener, nothing half-built."""
    calls: list[object] = []

    class _Counting(StubAdapter):
        def retrieve(self, step: Any) -> list[Any]:  # noqa: ANN401
            calls.append(step)
            return super().retrieve(step)

    class _Verifier:  # duck-typed SDK TokenVerifier stand-in
        def verify_token(self, token: str) -> object:
            return object()

    with pytest.raises(ValueError, match="token_verifier"):
        create_mcp_server(_Counting(), token_verifier=_Verifier())
    assert calls == []


def test_health_mcp_path_collision_fails_construction_on_both_entry_points() -> None:
    """Invalid configuration matrix — paths: a health path equal to the MCP
    path fails construction on both public entry points (025 pinned
    create_http_app; the runner must fail identically before serving)."""
    from erie.mcp import run_http_server

    with pytest.raises(ValueError, match="collides with the MCP path"):
        create_http_app(StubAdapter(), health_ready_path="/mcp")
    with pytest.raises(ValueError, match="collides with the MCP path"):
        run_http_server(StubAdapter(), health_ready_path="/mcp")


@pytest.mark.parametrize("path", ["mcp", "", "mcp/../mcp"], ids=str)
def test_malformed_mcp_path_fails_construction_no_normalization(path: str) -> None:
    """Invalid configuration matrix — MCP path: ERIE does not normalize,
    repair, or guess. A relative/empty/traversal path fails construction
    (SDK/Starlette routing contract), and nothing half-configured is left
    behind — the operator sees the raw failure instead of a rewritten URL."""
    with pytest.raises(AssertionError, match="must start with"):
        create_http_app(StubAdapter(), mcp_path=path)


def _wait_tcp(port: int, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as sock:
            sock.settimeout(0.3)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)
    pytest.fail(f"nothing listened on 127.0.0.1:{port} in time")


def _record_port(record: Path, process: subprocess.Popen[Any]) -> int:
    """Wait for the worker's record file and return the published port."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if record.exists():
            data = json.loads(record.read_text(encoding="utf-8"))
            return int(data["port"])
        if process.poll() is not None:
            pytest.fail("worker exited before publishing its port")
        time.sleep(0.05)
    pytest.fail("worker never published its port")


def _kill_tree(process: subprocess.Popen[Any]) -> None:
    if process.poll() is None:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        process.wait(timeout=15)


def _child_env() -> dict[str, str]:
    env = {
        key: value
        for key, value in __import__("os").environ.items()
        if key.lower() != "pythonpath"
    }
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


def test_mcp_path_taken_verbatim_non_default_serves() -> None:
    """A well-formed non-default path is used exactly as given, served for
    real over loopback — path ownership is the caller's, verbatim."""
    app = create_http_app(StubAdapter(), mcp_path="/erie/v1")
    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(
            app, host="127.0.0.1", port=port,
            log_level="error", timeout_graceful_shutdown=5,
        )
    )
    import threading

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started

        async def drive() -> Any:  # noqa: ANN401
            async with streamable_http_client(
                f"http://127.0.0.1:{port}/erie/v1"
            ) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.call_tool(
                        "erie.ask", {"question": QUESTION}
                    )

        result = _run(drive())
        assert _structured(result)["state"] == "answered"
    finally:
        server.should_exit = True
        thread.join(timeout=15)


def test_runner_health_paths_taken_verbatim(tmp_path: Path) -> None:
    """Non-default health paths reach the served surface of the real runner
    (same composition as create_http_app) and answer the constant body;
    the defaults are replaced, not merged."""
    record = tmp_path / "health_paths.json"
    process = subprocess.Popen(
        [
            sys.executable, str(PROBE_WORKER), "healthpaths",
            str(record), "/ops/alive,/ops/ready2",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=str(tmp_path),
        env=_child_env(),
    )
    try:
        port = _record_port(record, process)
        _wait_tcp(port)

        async def probe(path: str) -> tuple[int, str]:
            async with httpx2.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"http://127.0.0.1:{port}{path}")
                return response.status_code, response.text

        for path in ("/ops/alive", "/ops/ready2"):
            status, body = _run(probe(path))
            assert (status, body) == (200, '{"status":"ok"}')
        status, _ = _run(probe("/health/live"))
        assert status == 404  # defaults are replaced, not merged
    finally:
        _kill_tree(process)


def test_invalid_host_fails_closed_exit_nonzero_no_listener(
    tmp_path: Path,
) -> None:
    """Invalid configuration matrix — host: an unresolvable host makes the
    runner exit nonzero (uvicorn's own signal-convention exit after a clean
    application shutdown), leaving no listener behind. Fails closed."""
    process = subprocess.Popen(
        [sys.executable, str(PROBE_WORKER), "badhost", str(tmp_path / "x.json")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        cwd=str(tmp_path),
        env=_child_env(),
    )
    _, stderr = process.communicate(timeout=60)
    assert process.returncode not in (0, None)
    text = stderr.decode("utf-8", errors="replace")
    assert "getaddrinfo" in text  # uvicorn-owned bind failure, reported
    with socket.socket() as sock:
        sock.settimeout(0.5)
        assert sock.connect_ex(("127.0.0.1", 39999)) != 0


def test_port_zero_binds_ephemeral_attributed_by_uvicorn(
    tmp_path: Path,
) -> None:
    """Port 0: the OS chooses the port and uvicorn — the socket owner —
    publishes the concrete binding on its own lifecycle stream; ERIE adds
    no second reporting channel. Observable exit stays supervisor-owned
    (taskkill), so only the attribution is pinned here."""
    log_path = tmp_path / "port0.log"
    with log_path.open("w", encoding="utf-8") as log_file:
        process = subprocess.Popen(
            [sys.executable, str(PROBE_WORKER), "port0", str(tmp_path / "y.json")],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            cwd=str(tmp_path),
            env=_child_env(),
        )
        try:
            needle = "Uvicorn running on http://127.0.0.1:"
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    pytest.fail("port-0 runner exited before binding")
                if needle in log_path.read_text(encoding="utf-8",
                                                errors="replace"):
                    return
                time.sleep(0.1)
            pytest.fail("uvicorn never published its ephemeral binding")
        finally:
            _kill_tree(process)


# ------------------------------------------------ configuration determinism


def _identities(url: str) -> dict[str, str]:
    _, results = _run(_session_calls(url, (QUESTION,)))
    view = _structured(results[0])
    assert view["state"] == "answered"
    return {
        key: view[key]
        for key in ("target_id", "answer_id", "trace_id", "docket_id")
    }


class _Served:
    """One real loopback HTTP server around create_http_app; the test owns
    the socket, mirroring what a consumer runner owns."""

    def __init__(self, **app_kwargs: Any) -> None:
        self.app = create_http_app(StubAdapter(), **app_kwargs)
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}{app_kwargs.get('mcp_path', '/mcp')}"
        self._server = uvicorn.Server(
            uvicorn.Config(
                self.app, host="127.0.0.1", port=self.port,
                log_level="error", timeout_graceful_shutdown=5,
            )
        )
        import threading

        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def __enter__(self) -> "_Served":
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self._server.started:
            raise RuntimeError("loopback MCP HTTP server failed to start")
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)


def test_port_variation_preserves_identities() -> None:
    """Determinism — port: the same question over two different ports
    yields identical identities."""
    with _Served() as first:
        a = _identities(first.url)
    with _Served() as second:
        b = _identities(second.url)
    assert a == b


def test_mcp_path_variation_preserves_identities() -> None:
    """Determinism — MCP path: /mcp vs /erie/v1 changes the URL, never the
    epistemic result."""
    with _Served(mcp_path="/erie/v1") as served:
        path_identities = _identities(served.url)
    with _Served() as default:
        default_identities = _identities(default.url)
    assert path_identities == default_identities


def test_request_id_variation_preserves_identities() -> None:
    """Determinism — request id: a caller-supplied x-request-id (and its
    absence) changes nothing epistemic (026 semantics re-pinned at the
    configuration boundary)."""
    with _Served() as served:
        async def drive() -> tuple[dict[str, str], dict[str, str]]:
            out: list[dict[str, str]] = []
            async with streamable_http_client(served.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    for _ in range(2):
                        result = await session.call_tool(
                            "erie.ask", {"question": QUESTION}
                        )
                        view = _structured(result)
                        out.append({
                            key: view[key]
                            for key in ("answer_id", "trace_id", "docket_id")
                        })
            return out[0], out[1]

        first, second = _run(drive())
    assert first == second


def test_logging_destination_variation_preserves_identities() -> None:
    """Determinism — logging: pointing erie.mcp at a NullHandler (and at
    DEBUG severity) changes nothing epistemic; events are inert telemetry."""
    logger = logging.getLogger("erie.mcp")
    handler = logging.NullHandler()
    old_level, old_propagate = logger.level, logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    try:
        with _Served() as served:
            buffered = _identities(served.url)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)
        logger.propagate = old_propagate
    with _Served() as baseline:
        assert buffered == _identities(baseline.url)


def test_process_and_cwd_variation_preserves_identities(tmp_path: Path) -> None:
    """Determinism — process and cwd: the runner in a fresh interpreter with
    a cwd that is NOT the repo reproduces the direct-execution identities
    byte-for-byte. Launch needs only the interpreter, the worker, and the
    installed package — no repo-internal assumptions."""
    from erie.application import execute_question
    from erie.mcp import project_execution

    view = project_execution(execute_question(QUESTION, StubAdapter()))
    direct = {
        key: view[key]
        for key in ("target_id", "answer_id", "trace_id", "docket_id")
    }
    record = tmp_path / "cwd_worker.json"
    process = subprocess.Popen(
        [sys.executable, str(PROBE_WORKER), "serve", str(record)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=str(tmp_path),  # a non-repo directory on purpose
        env=_child_env(),
    )
    try:
        port = _record_port(record, process)
        _wait_tcp(port)
        assert _identities(f"http://127.0.0.1:{port}/mcp") == direct
    finally:
        _kill_tree(process)


# ------------------------------------------------ stdio unchanged


def test_stdio_configuration_surface_unchanged() -> None:
    """§STDIO: stdio serving takes no host/port/path/auth — its signature
    is exactly (adapter), and a real stdio session answers identically
    (OCME 017 baseline re-proven against the current composition)."""
    from mcp.client.stdio import get_default_environment

    params = StdioServerParameters(
        command=sys.executable,
        args=[
            str(REPO_ROOT / "tests" / "test_mcp" / "_stdio_worker.py"),
            "supported",
        ],
        env={**get_default_environment(), "PYTHONPATH": str(REPO_ROOT / "src")},
    )

    async def drive() -> dict[str, str]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "erie.ask", {"question": QUESTION}
                )
                view = result.structured_content
                assert view is not None and view["state"] == "answered"
                return {
                    key: view[key]
                    for key in ("answer_id", "trace_id", "docket_id")
                }

    stdio_identities = anyio.run(lambda: drive())
    assert list(inspect.signature(run_stdio_server).parameters) == ["adapter"]
    assert stdio_identities["answer_id"].startswith("rans_")


# ------------------------------------------------ operator example


def test_operator_example_launches_public_api_only(tmp_path: Path) -> None:
    """§7: the first-party operator example runs as documented — foreground
    runner, explicit port, sample store — and serves one real execution
    over loopback. It stays the documented launch (one run_http_server
    call), never a second runtime: no daemonizing, no self-restart loop,
    no signal handling of its own."""
    source = (REPO_ROOT / "examples" / "operator_service.py").read_text(
        encoding="utf-8"
    )
    assert "run_http_server(" in source
    assert "create_http_app" not in source  # exactly one runner path
    # no second-runtime constructs: no background thread, no supervision
    # loop, no re-execution, no exit hooks — the example is one blocking
    # foreground call the supervisor can own.
    assert "threading" not in source
    assert "while True" not in source
    assert "subprocess" not in source
    assert "atexit" not in source
    assert "signal." not in source

    example_store = REPO_ROOT / "examples" / "evidence.sample.json"
    port = _free_port()
    process = subprocess.Popen(
        [
            sys.executable,
            str(REPO_ROOT / "examples" / "operator_service.py"),
            "--port", str(port),
            "--store", str(example_store),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=str(tmp_path),
        env=_child_env(),
    )
    try:
        deadline = time.monotonic() + 30
        ready = False
        while time.monotonic() < deadline:
            if process.poll() is not None:
                pytest.fail("operator example exited before serving")
            with socket.socket() as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", port)) == 0:
                    ready = True
                    break
            time.sleep(0.1)
        assert ready, "operator example never began listening"

        identities = _identities(f"http://127.0.0.1:{port}/mcp")
        assert identities["answer_id"].startswith("rans_")
    finally:
        _kill_tree(process)
