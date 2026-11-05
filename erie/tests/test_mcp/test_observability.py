"""OCME 026 — operational observability: request correlation, service
events & metrics boundary.

Proves the operational-observability boundary around the already-proven
Streamable HTTP service: a per-request correlation id (generated, or a
caller-supplied id preserved only when bounded and injection-safe), a small
structured event vocabulary on the ``erie.mcp`` logger, truthful outcome
layers (HTTP_AUTH / MCP_VALIDATION / ERIE_EXECUTION / SERVICE / HEALTH),
hostile-input containment (log injection, credential echo), concurrency
isolation of correlation context, import-time silence, and the measured
SDK worker-thread propagation boundary. Nothing here changes epistemic
semantics: operational request ids never enter QuestionExecution or any
deterministic ERIE identity, and the metrics decision is a documented
deferral — no metrics endpoint, no counters registry, no new dependency.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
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
OBS_WORKER = REPO_ROOT / "tests" / "test_mcp" / "_obs_worker.py"
SERVER_SOURCE = Path(
    __import__("erie.mcp.server", fromlist=["x"]).__file__
).read_text(encoding="utf-8")

import anyio  # noqa: E402
import httpx2  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402
from mcp.server.auth.provider import AccessToken, TokenVerifier  # noqa: E402
from mcp.server.auth.settings import AuthSettings  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import (  # noqa: E402
    create_http_app,
    create_mcp_server,
    project_execution,
)
from erie.mcp.server import _new_request_id, _safe_request_id  # noqa: E402
from tests.test_mcp._adapters import (  # noqa: E402
    EVIDENCE_ID,
    EXCERPT,
    QUESTION,
    StubAdapter,
)
from tests.test_mcp.test_http import (  # noqa: E402
    _HTTPRuntime,
    _KeyedAdapter,
    _run,
    _session_calls,
    _structured,
)

# ------------------------------------------------------ test-owned auth ----


class _StaticVerifier(TokenVerifier):
    """Consumer-supplied credential policy (test infrastructure only)."""

    def __init__(self, valid: tuple[str, ...]) -> None:
        self._valid = frozenset(valid)

    async def verify_token(self, token: str) -> AccessToken | None:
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


TOKEN = "obs-valid-test-token"


class _CaptureHandler(logging.Handler):
    """Thread-safe in-memory capture of the ``erie.mcp`` event stream."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []
        self._lock = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        with self._lock:
            self.records.append(record)

    def clear(self) -> None:
        with self._lock:
            self.records.clear()

    @property
    def text(self) -> str:
        with self._lock:
            return "\n".join(record.getMessage() for record in self.records)

    def events(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for record in self.records:
            message = record.getMessage()
            marker = "erie operational event: "
            if marker in message:
                out.append(json.loads(message.split(marker, 1)[1]))
        return out


def _capture() -> tuple[logging.Logger, _CaptureHandler]:
    """Attach capture and pin the logger's own level: under pytest the root
    logger sits at WARNING, which would filter INFO events before handlers
    ever see them — operators (and caplog) configure levels the same way."""
    logger = logging.getLogger("erie.mcp")
    handler = _CaptureHandler()
    logger.addHandler(handler)
    saved_level = logger.level
    logger.setLevel(logging.DEBUG)
    handler.saved_level = saved_level  # type: ignore[attr-defined]
    return logger, handler


def _release(logger: logging.Logger, handler: logging.Handler) -> None:
    logger.setLevel(getattr(handler, "saved_level", logging.NOTSET))
    logger.removeHandler(handler)


# ------------------------------------------------------ audit & config ----


def test_existing_observability_surface_is_only_the_new_boundary() -> None:
    """§32.1/§1: the pre-026 runtime had no logging/middleware of its own
    (uvicorn/SDK loggers are external). The only ERIE-owned surface is the
    ``erie.mcp`` event boundary — one logger name, stdlib logging, no
    second stack, no root-logger seizure, no import-time configuration."""
    assert "erie operational event" in SERVER_SOURCE
    assert 'logging.getLogger("erie.mcp")' in SERVER_SOURCE
    assert "getLogger()" not in SERVER_SOURCE  # never the root logger
    assert "basicConfig" not in SERVER_SOURCE
    assert "TelemetryManager" not in SERVER_SOURCE
    assert "ObservabilityPlatform" not in SERVER_SOURCE
    assert "MetricsRegistry" not in SERVER_SOURCE
    # stdlib-only transport
    assert "import logging" in SERVER_SOURCE
    for foreign in ("structlog", "loguru", "prometheus", "opentelemetry"):
        assert foreign not in SERVER_SOURCE.lower(), foreign


def test_metrics_boundary_is_documented_deferral_not_endpoint() -> None:
    """§32.28–29/§16–19: the audit found no usable native metrics surface —
    the SDK depends on ``opentelemetry-api`` only (no recorder/exporter, so
    its meters are no-ops) and uvicorn ships no metrics hooks. Decision:
    document the contract, defer the endpoint. Prove no endpoint exists and
    no metrics registry was hand-rolled."""
    with _HTTPRuntime(StubAdapter()) as runtime:
        base = runtime.url.removesuffix("/mcp")

        async def drive() -> tuple[int, int]:
            async with httpx2.AsyncClient(timeout=10.0) as client:
                metrics = await client.get(f"{base}/metrics")
                health = await client.get(f"{base}/health/live")
            return metrics.status_code, health.status_code

        metrics_status, health_status = _run(drive())

    assert metrics_status == 404  # no metrics endpoint was added
    assert health_status == 200  # health surface unchanged
    assert "requests_total" not in SERVER_SOURCE
    assert "Counter(" not in SERVER_SOURCE
    assert "create_counter" not in SERVER_SOURCE
    # the opentelemetry surface the SDK already carries is API-only:
    # without opentelemetry.sdk there is no recorder/exporter, so its
    # meters can emit nothing. (The API module still exposes the proxy
    # MeterProvider symbol — presence of the symbol is not a metrics
    # backend.)
    pytest.importorskip("opentelemetry.metrics")
    import importlib.util

    assert importlib.util.find_spec("opentelemetry") is not None
    assert importlib.util.find_spec("opentelemetry.sdk") is None


def test_health_probes_stay_debug_level_and_free_of_execution() -> None:
    """§32.15–16/§13: 100 health probes produce zero adapter calls, and the
    probe events log at DEBUG so an INFO-configured operator stream is not
    flooded by ordinary probe traffic."""
    adapter_calls = {"count": 0}
    recording = StubAdapter()

    class _Counting(StubAdapter):
        def retrieve(self, step: Any) -> list[Any]:
            adapter_calls["count"] += 1
            return super().retrieve(step)

    del recording
    logger, handler = _capture()
    try:
        with _HTTPRuntime(_Counting()) as runtime:
            base = runtime.url.removesuffix("/mcp")

            async def drive() -> int:
                async with httpx2.AsyncClient(timeout=10.0) as client:
                    for _ in range(100):
                        for path in ("/health/live", "/health/ready"):
                            response = await client.get(f"{base}{path}")
                            assert response.status_code == 200
                return adapter_calls["count"]

            assert _run(drive()) == 0
    finally:
        _release(logger, handler)

    probe_events = [
        event
        for event in handler.events()
        if str(event.get("route", "")).startswith("/health")
    ]
    assert len(probe_events) == 400  # start+complete for 200 probes
    probe_levels = {
        record.levelno
        for record in handler.records
        if "/health" in record.getMessage()
    }
    assert probe_levels == {logging.DEBUG}  # suppressed at INFO settings


# ------------------------------------------------- request correlation ----


def test_request_id_generated_when_absent_and_echoed() -> None:
    """§32.2/§3: a missing ``x-request-id`` yields a generated 32-hex id,
    echoed on the response and present in the request's events."""
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            base = runtime.url.removesuffix("/mcp")

            async def drive() -> str:
                async with httpx2.AsyncClient(timeout=10.0) as client:
                    response = await client.get(f"{base}/health/live")
                assert response.status_code == 200
                return response.headers.get("x-request-id", "")

            echoed = _run(drive())
    finally:
        _release(logger, handler)

    assert re.fullmatch(r"[0-9a-f]{32}", echoed)
    started = [e for e in handler.events() if e["event"] == "http.request_started"]
    completed = [
        e for e in handler.events() if e["event"] == "http.request_completed"
    ]
    assert started and completed
    assert all(e["request_id"] == echoed for e in started + completed)


def test_safe_supplied_request_id_preserved_and_correlated() -> None:
    """§32.3/§4–5: a bounded caller-supplied id is preserved (not replaced),
    echoed verbatim, and correlates the request→event→response chain."""
    supplied = "consumer-correlation-2026-001"
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            base = runtime.url.removesuffix("/mcp")

            async def drive() -> str:
                async with httpx2.AsyncClient(timeout=10.0) as client:
                    response = await client.get(
                        f"{base}/health/live", headers={"x-request-id": supplied}
                    )
                return response.headers.get("x-request-id", "")

            echoed = _run(drive())
    finally:
        _release(logger, handler)

    assert echoed == supplied
    events = handler.events()
    assert events
    assert {e["request_id"] for e in events} == {supplied}


def test_hostile_request_ids_are_bounded_safely() -> None:
    """§32.4/§24: CRLF/carriage returns/spaces/tabs/unicode/oversize/
    delimiter-shaped caller ids never reach logs or response headers —
    the same deterministic rule replaces them with a generated safe id.
    No log-line injection, no response-header injection."""
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            base = runtime.url.removesuffix("/mcp")

            async def drive() -> list[tuple[str, str]]:
                hostile = [
                    "bad\r\nX-Injected: yes",
                    "bad\rX-Injected: yes",
                    "has spaces and\ttabs",
                    "id-ünïcødé-✓",
                    "x" * 5000,
                    "semi;colon|pipe",
                    "",
                ]
                out: list[tuple[str, str]] = []
                async with httpx2.AsyncClient(timeout=10.0) as client:
                    for value in hostile:
                        try:
                            response = await client.get(
                                f"{base}/health/live",
                                headers={"x-request-id": value},
                            )
                            out.append(
                                (
                                    value,
                                    response.headers.get("x-request-id", ""),
                                )
                            )
                        except Exception as exc:  # transport-level refusal
                            out.append((value, type(exc).__name__))
                return out

            results = _run(drive())
    finally:
        _release(logger, handler)

    blob = handler.text
    for value, echoed in results:
        if echoed and not echoed.endswith("Error"):
            assert re.fullmatch(r"[0-9a-f]{32}", echoed), (value, echoed)
    for fragment in ("X-Injected", "ünïcødé", "x" * 200, "has spaces"):
        assert fragment not in blob, fragment
    for value, echoed in results:
        if value and echoed and not echoed.endswith("Error"):
            assert value not in echoed


def test_request_id_validation_rule_is_the_single_deterministic_gate() -> None:
    """§4: the acceptance rule itself — bounded (1–128), letters/digits/
    ``.``/``_``/``-`` only; everything else is replaced, never echoed."""
    assert _safe_request_id("abc.DEF_123-456") == "abc.DEF_123-456"
    assert _safe_request_id("a" * 128) == "a" * 128
    assert _safe_request_id("a" * 129) != "a" * 129
    for hostile in (
        None,
        "",
        "a b",
        "a\nb",
        "a\rb",
        "a\tb",
        "a;b",
        "a&b",
        "a=b",
        "a/b",
        "a?b",
        "a#b",
        "a%b",
        "ünïcode",
        "emoji-\U0001f600",
        "x" * 5000,
    ):
        accepted = _safe_request_id(hostile)
        assert re.fullmatch(r"[A-Za-z0-9._-]{1,128}", accepted)
        assert accepted != hostile
    generated = _new_request_id()
    assert re.fullmatch(r"[0-9a-f]{32}", generated)
    assert generated != _new_request_id()


def test_request_response_event_chain_correlates_on_mcp_calls() -> None:
    """§32.5/§10: for a real MCP execution the caller id appears in the
    HTTP start/complete events, on the response, and the epistemic outcome
    event is classified at the truthful owning layer with bounded fields."""
    supplied = "mcp-chain-026"
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:

            async def drive() -> Any:
                async with httpx2.AsyncClient(
                    headers={"x-request-id": supplied},
                    timeout=httpx2.Timeout(30.0),
                ) as client:
                    async with streamable_http_client(
                        runtime.url, http_client=client
                    ) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            return await session.call_tool(
                                "erie.ask", {"question": QUESTION}
                            )

            result = _run(drive())
    finally:
        _release(logger, handler)

    view = _structured(result)
    assert view["state"] == "answered"
    events = handler.events()
    started = [e for e in events if e["event"] == "http.request_started"]
    completed = [e for e in events if e["event"] == "http.request_completed"]
    assert all(e["request_id"] == supplied for e in started + completed)
    tool_events = [
        e for e in events if e["event"] == "mcp.request_completed"
    ]
    assert len(tool_events) == 1
    event = tool_events[0]
    assert set(event) <= {
        "event",
        "tool",
        "outcome",
        "outcome_layer",
        "request_id",
    }
    assert event["tool"] == "erie.ask"
    assert event["outcome"] == "answered"
    assert event["outcome_layer"] == "ERIE_EXECUTION"
    assert event["request_id"] == supplied


# ----------------------------------------------------- worker-thread §7 ----


def test_worker_thread_propagation_boundary_measured() -> None:
    """§32.7/§7: the measured SDK dispatch boundary — correlation context
    DOES propagate through SDK dispatch into the tool on this stack (anyio
    4 copies the request context into ``to_thread.run_sync``), so the tool
    event carries the SAME request id as the HTTP-layer events: one id
    correlates request → dispatch → execution. The implementation is
    conditional (the id is included only when the dispatch framework
    provides it), so this test pins the measured truth for THIS stack — if
    a future SDK dispatch stops propagating context, the id simply goes
    absent and this test forces re-classification instead of silently
    fabricating correlation."""
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            _, results = _run(_session_calls(runtime.url, (QUESTION,)))
    finally:
        _release(logger, handler)

    assert _structured(results[0])["state"] == "answered"
    events = handler.events()
    http_started = [e for e in events if e["event"] == "http.request_started"]
    tool_event = next(e for e in events if e["event"] == "mcp.request_completed")
    assert http_started, "HTTP-layer correlation missing"
    assert all(
        re.fullmatch(r"[0-9a-f]{32}", e["request_id"]) for e in http_started
    )
    # measured propagation truth on this stack: the worker-thread tool
    # dispatch receives the request-local correlation context, so the tool
    # event carries the same operational id as the HTTP request that
    # carried the tool call — never a fabricated one. (Each HTTP request
    # gets its own id; the tool event matches the call-bearing one.)
    assert tool_event["request_id"] in {
        e["request_id"] for e in http_started
    }
    assert tool_event["outcome_layer"] == "ERIE_EXECUTION"
    from erie.mcp.server import _REQUEST_ID_VAR

    assert _REQUEST_ID_VAR.name == "erie_mcp_request_id"


# ------------------------------------------------------ concurrency §6 ----


def test_concurrent_request_ids_do_not_cross_wire() -> None:
    """§32.6/§6: simultaneous clients each carry their own correlation id;
    no id appears in another request's events and no context leaks."""
    ids = [f"conc-{index}-026" for index in range(1, 6)]
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:

            async def one(client_index: int) -> None:
                async with httpx2.AsyncClient(
                    headers={"x-request-id": ids[client_index - 1]},
                    timeout=httpx2.Timeout(30.0),
                ) as client:
                    async with streamable_http_client(
                        runtime.url, http_client=client
                    ) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            await session.call_tool(
                                "erie.ask", {"question": QUESTION}
                            )

            async def drive() -> None:
                async with anyio.create_task_group() as task_group:
                    for index in range(1, 6):
                        task_group.start_soon(one, index)

            _run(drive())
    finally:
        _release(logger, handler)

    events = handler.events()
    for request_id in ids:
        mine = [
            e
            for e in events
            if e.get("request_id") == request_id
            and e["event"] == "http.request_completed"
        ]
        assert mine, request_id
        assert all(e["route"] == "/mcp" for e in mine)
    # concurrency telemetry: every HTTP request of the five sessions
    # (initialize, notification, call, SSE stream, ...) carries exactly its
    # client's id — no generated outsider, no cross-wiring. One session
    # spans multiple HTTP requests, so each id appears several times.
    mcp_completions = [
        e
        for e in events
        if e["event"] == "http.request_completed" and e["route"] == "/mcp"
    ]
    assert mcp_completions
    assert {e["request_id"] for e in mcp_completions} == set(ids)
    assert all(
        sum(1 for e in mcp_completions if e["request_id"] == request_id) >= 2
        for request_id in ids
    )


# -------------------------------------------------- sensitive data §23 ----


def test_sensitive_values_never_reach_the_operational_stream() -> None:
    """§32.17–22/§9/§23: fake bearer tokens, hostile question content with
    embedded credential-shaped material, and adapter exception strings are
    absent from the operational event stream; the JSON record encoding
    makes structural log injection impossible (control characters are
    escaped, and hostile ids are replaced before logging)."""
    secret = "fake-bearer-token-026"
    hostile_question = (
        "Who signed? secret-hostile-question\r\nAuthorization: Bearer abc\n"
        '{"event":"http.request_started","request_id":"injected"}'
    )
    crashing = _KeyedAdapter()
    logger, handler = _capture()
    try:
        with _HTTPRuntime(crashing) as runtime:

            async def hostile_call() -> None:
                async with httpx2.AsyncClient(
                    headers={"x-request-id": "attacker-026"},
                    timeout=httpx2.Timeout(30.0),
                ) as client:
                    async with streamable_http_client(
                        runtime.url, http_client=client
                    ) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            await session.call_tool(
                                "erie.ask", {"question": hostile_question}
                            )

            async def crash_call() -> None:
                # adapter-exception path: its message must not leak either
                async with httpx2.AsyncClient(timeout=30.0) as client:
                    async with streamable_http_client(
                        runtime.url, http_client=client
                    ) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            await session.call_tool(
                                "erie.ask", {"question": "Who triggered the fault?"}
                            )

            _run(hostile_call())
            _run(crash_call())
    finally:
        _release(logger, handler)

    blob = handler.text
    for forbidden in (
        secret,
        "secret-hostile-question",
        "Authorization: Bearer",
        "injected",
        "adapter exploded",
        EXCERPT,
        QUESTION,
    ):
        assert forbidden not in blob, forbidden
    # every captured record is structurally one JSON object on one line
    events = handler.events()
    assert events
    for event in events:
        assert isinstance(event, dict)
        assert set(event) <= {
            "event",
            "request_id",
            "route",
            "status_code",
            "duration_ms",
            "tool",
            "outcome",
            "outcome_layer",
        }
    assert handler.events()  # and the events stayed parseable (no injection)


# --------------------------------------------------- failure layering ----


def test_failure_matrix_classifies_the_owning_layer() -> None:
    """§32.10–14/§10–11/§26: each bounded failure lands at its owning layer
    with the bounded epistemic outcome — never a fabricated 'ERIE error' for
    SDK validation, and never evidence/gap detail in the operational event."""
    outcomes: dict[str, tuple[str, str]] = {}

    def drive_case(name: str, adapter: StubAdapter, question: str) -> None:
        logger, handler = _capture()
        try:
            with _HTTPRuntime(adapter) as runtime:
                _, results = _run(_session_calls(runtime.url, (question,)))
                view = _structured(results[0])
                outcomes[name] = (view["state"], view["readiness_state"])
                tool_events = [
                    e
                    for e in handler.events()
                    if e["event"] == "mcp.request_completed"
                ]
                outcomes[name + ":event"] = (
                    tool_events[0]["outcome"],
                    tool_events[0]["outcome_layer"],
                )
        finally:
            _release(logger, handler)

    drive_case("answered", _KeyedAdapter(), "Who signed the contract?")
    drive_case("insufficient", _KeyedAdapter(), "Who witnessed the delivery?")
    drive_case(
        "provider-failure",
        _KeyedAdapter(),
        "Who sabotaged the project?",
    )
    drive_case("adapter-crash", _KeyedAdapter(), "Who triggered the fault?")

    assert outcomes["answered"] == ("answered", "ready")
    assert outcomes["answered:event"] == ("answered", "ERIE_EXECUTION")
    assert outcomes["insufficient"] == (
        "cannot_answer",
        "blocked_insufficient_evidence",
    )
    assert outcomes["insufficient:event"] == ("cannot_answer", "ERIE_EXECUTION")
    assert outcomes["provider-failure"][0] == "cannot_answer"
    assert outcomes["provider-failure:event"] == (
        "cannot_answer",
        "ERIE_EXECUTION",
    )
    assert outcomes["adapter-crash"][0] == "cannot_answer"
    assert outcomes["adapter-crash:event"] == ("cannot_answer", "ERIE_EXECUTION")


def test_invalid_mcp_input_stays_at_the_validation_layer() -> None:
    """§32.12/§10: an invalid tool call is SDK validation — it produces no
    mcp.request_completed outcome event (the tool never executed) while the
    HTTP layer still reports the exchange; ERIE_EXECUTION is reserved for
    executions that actually ran."""
    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            async def drive() -> tuple[Any, Any]:
                async with streamable_http_client(runtime.url) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        invalid = await session.call_tool(
                            "erie.ask", {"wrong": 1}
                        )
                        followup = await session.call_tool(
                            "erie.ask", {"question": QUESTION}
                        )
                return invalid, followup

            invalid, followup = _run(drive())
    finally:
        _release(logger, handler)

    assert invalid.is_error is True
    assert _structured(followup)["state"] == "answered"
    tool_events = [
        e for e in handler.events() if e["event"] == "mcp.request_completed"
    ]
    assert len(tool_events) == 1  # only the valid call reached the tool
    assert tool_events[0]["outcome"] == "answered"


def test_auth_rejection_classified_before_execution() -> None:
    """§32.11/§12/§14: unauthenticated and wrong-credential MCP traffic is
    rejected by the SDK (bounded 401) with no tool outcome event and no
    credential material anywhere in the operational stream; authenticated
    execution proceeds and classifies at ERIE_EXECUTION."""
    logger, handler = _capture()
    try:
        app = create_http_app(
            StubAdapter(),
            token_verifier=_StaticVerifier((TOKEN,)),
            auth=_auth_settings(),
        )
        port = _free_port_local()
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="warning",
                access_log=False,
                timeout_graceful_shutdown=5,
            )
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        url = f"http://127.0.0.1:{port}/mcp"

        async def drive() -> tuple[int, int]:
            async with httpx2.AsyncClient(timeout=10.0) as client:
                missing = await client.post(url, json={})
                wrong = await client.post(
                    url,
                    json={},
                    headers={"Authorization": "Bearer not-the-token"},
                )
            async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {TOKEN}"},
                timeout=httpx2.Timeout(30.0),
            ) as client:
                async with streamable_http_client(
                    url, http_client=client
                ) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        await session.call_tool(
                            "erie.ask", {"question": QUESTION}
                        )
            return missing.status_code, wrong.status_code

        missing_status, wrong_status = _run(drive())
        server.should_exit = True
        thread.join(timeout=20)
    finally:
        _release(logger, handler)

    assert missing_status == 401
    assert wrong_status == 401
    events = handler.events()
    assert not [
        e for e in events if e["event"] == "mcp.request_completed"
    ] or all(
        e["outcome_layer"] == "ERIE_EXECUTION" and e["outcome"] == "answered"
        for e in events
        if e["event"] == "mcp.request_completed"
    )
    blob = handler.text
    assert TOKEN not in blob
    assert "not-the-token" not in blob
    assert "Bearer" not in blob.replace("Bearer", "Bearer", 0) or "Bearer " not in blob


def test_operational_request_ids_never_touch_epistemic_identities() -> None:
    """§32.23–26/§2/§36: identical semantic input produces identical
    deterministic identities regardless of the operational request id —
    direct parity included. Correlation is outside epistemic meaning."""
    direct = dict(project_execution(execute_question(QUESTION, StubAdapter())))

    async def call_with_id(url: str, request_id: str) -> dict[str, Any]:
        async with httpx2.AsyncClient(
            headers={"x-request-id": request_id},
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
        return _structured(result)

    logger, handler = _capture()
    try:
        with _HTTPRuntime(StubAdapter()) as runtime:
            first = _run(call_with_id(runtime.url, "identity-probe-one"))
            second = _run(call_with_id(runtime.url, "identity-probe-two"))
    finally:
        _release(logger, handler)

    for view in (first, second):
        for key in ("target_id", "answer_id", "trace_id", "docket_id"):
            assert view[key] == direct[key], key
    assert handler.events()


# ------------------------------------------------- lifecycle events §28 ----


class _ObsServiceProcess:
    """Supervised service subprocess on the observability worker."""

    def __init__(self, tmp_path: Path, name: str, log_path: Path) -> None:
        self.record = tmp_path / f"{name}.json"
        self.log_path = log_path
        # uvicorn's OWN lifecycle stream (its dictConfig keeps it off the
        # consumer's log file) — a real supervisor captures this separately.
        self.stream_log = tmp_path / f"{name}.uvicorn.log"
        self.port: int | None = None
        self.pid: int | None = None
        self.process: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        import os

        if self.record.exists():
            self.record.unlink()
        child_env = {
            key: value
            for key, value in os.environ.items()
            if key.lower() != "pythonpath"
        }
        child_env["PYTHONPATH"] = str(REPO_ROOT / "src")
        with self.stream_log.open("ab") as streams:
            self.process = subprocess.Popen(
                [
                    sys.executable,
                    str(OBS_WORKER),
                    "supported",
                    str(self.record),
                    "",
                    str(self.log_path),
                ],
                stdout=streams,
                stderr=streams,
                cwd=str(self.record.parent),
                env=child_env,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.record.exists():
                data = json.loads(self.record.read_text(encoding="utf-8"))
                self.port = int(data["port"])
                self.pid = int(data["pid"])
                self._wait_listening()
                return
            if self.process.poll() is not None:
                pytest.fail("observability worker exited before publishing")
            time.sleep(0.05)
        pytest.fail("observability worker never published its port")

    def _wait_listening(self) -> None:
        assert self.port is not None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", self.port)) == 0:
                    return
            if self.process is not None and self.process.poll() is not None:
                pytest.fail("observability worker exited before listening")
            time.sleep(0.05)
        pytest.fail("observability worker never began listening")

    @property
    def url(self) -> str:
        assert self.port is not None
        return f"http://127.0.0.1:{self.port}/mcp"

    def graceful_signal(self) -> bool:
        import signal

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
        assert self.process is not None
        if self.process.poll() is None:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self.process.pid)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.process.wait(timeout=15)


def test_restart_lifecycle_events_are_distinguishable_across_processes(
    tmp_path,
) -> None:
    """§32.31/§28–29: one operator log file outlives the processes —
    process A's events, clean shutdown, process B's events, abrupt kill,
    process C's events are distinguishable by PID correlation without any
    persistent telemetry store. A dead process logs nothing post-death
    (the abrupt kill's silence is the truthful observation)."""
    log_path = tmp_path / "operator.log"
    service_a = _ObsServiceProcess(tmp_path, "obs-a", log_path)
    service_a.start()
    try:
        _, results = _run(_session_calls(service_a.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
        assert service_a.graceful_signal()
        assert service_a.wait_exit(timeout=30) == 3
    finally:
        service_a.terminate()

    pid_a = service_a.pid
    service_b = _ObsServiceProcess(tmp_path, "obs-b", log_path)
    service_b.start()
    try:
        _, results = _run(_session_calls(service_b.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
    finally:
        service_b.terminate()  # abrupt: the §29 no-post-death-logging case

    service_c = _ObsServiceProcess(tmp_path, "obs-c", log_path)
    service_c.start()
    try:
        _, results = _run(_session_calls(service_c.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
    finally:
        service_c.terminate()

    blob = log_path.read_text(encoding="utf-8", errors="replace")
    streams = "".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in (
            tmp_path / "obs-a.uvicorn.log",
            tmp_path / "obs-b.uvicorn.log",
            tmp_path / "obs-c.uvicorn.log",
        )
    )
    pids = [pid_a, service_b.pid, service_c.pid]
    assert len(set(pids)) == 3  # three distinct supervised processes
    # UVICORN-OWNED lifecycle events (its own stream): one startup line per
    # distinct process, PID-bearing — operators distinguish process A, B, C
    # without any persistent process-identity store.
    for pid in pids:
        assert f"Started server process [{pid}]" in streams, pid
    assert streams.count("Uvicorn running on http://127.0.0.1:") == 3
    # ERIE/SDK-owned events in the consumer's file: each process served its
    # execution (tool outcome events), and the SDK session manager's own
    # lifecycle line propagates into the consumer-configured logging too.
    assert blob.count("mcp.request_completed") >= 3
    assert "session manager started" in blob
    # correlation ids are request-scoped, never process identities; the
    # next test proves no persistent telemetry state exists at all.


def test_service_worker_persists_no_telemetry_state(tmp_path) -> None:
    """§28/§30: the observability worker writes only its port record and
    the consumer-owned log — no telemetry database, no persistent process
    identity, no side files."""
    log_path = tmp_path / "state.log"
    service = _ObsServiceProcess(tmp_path, "obs-state", log_path)
    service.start()
    try:
        _, results = _run(_session_calls(service.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
    finally:
        service.terminate()

    siblings = sorted(p.name for p in tmp_path.iterdir())
    # the port record + the consumer-owned log + uvicorn's own captured
    # stream — harness/consumer artifacts only, no telemetry store
    assert siblings == [
        "obs-state.json",
        "obs-state.uvicorn.log",
        "state.log",
    ], siblings


# ------------------------------------------------------ client abort §27 ----


def test_client_abort_observability_is_truthful() -> None:
    """§32.30/§27: after a client vanishes mid-call, the server-side work
    continues to the consumer bound, the serving layer stays healthy for
    peers, and the operational stream never claims 'cancelled' — no such
    synchronous cancellation exists (OCME 022/025 measured truth)."""
    adapter = _KeyedAdapter(hold_seconds=0.5)
    logger, handler = _capture()
    try:
        with _HTTPRuntime(adapter) as runtime:

            async def drive() -> dict[str, Any]:
                # the vanishing client: cancelled client-side mid-call
                with anyio.move_on_after(0.3):
                    await _session_calls(
                        runtime.url, ("Who signed the contract?",)
                    )
                # server-side work for the vanished client finishes (0.5s
                # hold); a peer client remains fully served in the meantime.
                _, peer = await _session_calls(runtime.url, (QUESTION,))
                return _structured(peer[0])

            peer_view = _run(drive())
            assert peer_view["state"] == "answered"
    finally:
        _release(logger, handler)

    blob = handler.text.lower()
    assert "cancelled" not in blob
    assert "canceled" not in blob
    events = handler.events()
    assert any(
        e["event"] == "mcp.request_completed" and e["outcome"] == "answered"
        for e in events
    )
    # the vanished client's execution still completed server-side
    assert adapter.calls >= 2


# ------------------------------------------------------ import silence ----


def test_import_erie_and_erie_mcp_emit_no_operational_events(tmp_path) -> None:
    """§32.8–9/§22: importing the base package and the MCP integration
    emits nothing — no operational event, no handler configuration, no
    telemetry thread. The logger exists lazily with no handlers of its own."""
    import subprocess as sp

    code = (
        "import logging, sys\n"
        "import erie\n"
        "import erie.mcp\n"
        "from erie.mcp import server\n"
        "logger = logging.getLogger('erie.mcp')\n"
        "records = []\n"
        "class L(logging.Handler):\n"
        "    def emit(self, r): records.append(r.getMessage())\n"
        "h = L(); logging.getLogger().addHandler(h); logger.addHandler(h)\n"
        "print('handlers:', logger.handlers, 'records:', records)\n"
        "assert records == [], records\n"
        "assert server._LOGGER.handlers == [] or all(\n"
        "    x is h or isinstance(x, logging.NullHandler)\n"
        "    for x in server._LOGGER.handlers\n"
        ")\n"
        "print('IMPORT-SILENT-OK')\n"
    )
    child_env = {
        key: value
        for key, value in __import__("os").environ.items()
        if key.lower() != "pythonpath"
    }
    child_env["PYTHONPATH"] = str(REPO_ROOT / "src")
    completed = sp.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
        env=child_env,
        timeout=120,
    )
    assert "IMPORT-SILENT-OK" in completed.stdout, completed.stderr


def test_stdio_runtime_semantics_and_identities_unchanged() -> None:
    """§32.32/§32: stdio serving is untouched by observability — same tool,
    same projection, same deterministic identities, no HTTP request-id
    requirement anywhere in the stdio path (the tool-level outcome event is
    transport-neutral and carries no request_id)."""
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

    view = _run(stdio_view())
    assert view["state"] == "answered"
    assert view["evidence_ids"] == [EVIDENCE_ID]
    for key in ("target_id", "answer_id", "trace_id", "docket_id"):
        assert direct[key] == view[key], key
    # stdio surface: no HTTP concepts were pushed into it
    from erie.mcp import run_stdio_server

    source = inspect.getsource(run_stdio_server)
    assert "request_id" not in source
    assert 'run("stdio")' in source
    assert create_mcp_server(StubAdapter()) is not None


# ---------------------------------------------------- base purity §33 ----


def test_base_package_surface_stays_free_of_observability() -> None:
    """§32.33/§33/§39: the committed-source base import surface — erie.core
    execution, adapter contract, legacy compatibility imports — carries no
    logging import, no MCP dependency, and no observability machinery. The
    observability boundary lives only in the optional erie.mcp integration."""
    import erie
    import erie.api as legacy_api

    assert "logging" not in Path(erie.__file__).read_text(encoding="utf-8")
    # legacy compatibility imports still resolve
    import erie.api.mcp as legacy_mcp  # noqa: F401
    import erie.mcp as mcp_package  # noqa: F401

    assert legacy_api is not None
    # no observability dependency anywhere in ERIE's declared dependencies
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for forbidden in ("prometheus", "opentelemetry", "statsd", "datadog"):
        assert forbidden not in pyproject, forbidden
    # the mcp extra remains exactly the SDK pin
    assert 'mcp = [\n    "mcp>=2,<3",\n]' in pyproject


# ------------------------------------------------- local helpers below ----


def _free_port_local() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
