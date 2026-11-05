"""Functional MCP stdio runtime for ERIE.

This module turns ERIE's application boundary into an MCP server using the
official SDK (``mcp`` 2.x, ``mcp.server.mcpserver.MCPServer``). The SDK owns
wire semantics: JSON-RPC framing, initialization, tool listing/call dispatch,
and stdio framing. ERIE owns only what belongs to it:

- which tool exists (``erie.ask``) and its ERIE-specific schema;
- provider injection (the consumer supplies the ``RetrievalAdapter``);
- mapping the application result onto the structured MCP result;
- preserving ERIE's epistemic distinctions and deterministic identities
  across the wire.

The MCP layer is an adapter over :mod:`erie.application`; it never reproduces
the cognition pipeline and never touches retrieval, sufficiency, readiness,
or rendering stages.

Error envelopes: input validation failures reach the client as protocol
errors (the SDK's ``ToolError``). Provider and adapter failures are ERIE
epistemic outcomes — ``retrieval_failures`` on a cannot-answer result — and
never abort the tool call. Truly unexpected adapter crashes surface as the
SDK's ``UnexpectedToolError`` rather than a fabricated epistemic result.

Transport: the SDK also owns wire semantics over Streamable HTTP.
:func:`create_http_app` composes the same server with the SDK's HTTP
application (its session manager runs through the app lifespan); it returns
an ASGI application and binds nothing. Binding is a deployment decision,
owned by the consumer (any ASGI server) or by :func:`run_http_server`, whose
safe default bind is loopback — never external exposure by accident.

Service lifecycle is also a layered boundary. :func:`create_http_app` can
add two minimal operational health routes (``/health/live`` and
``/health/ready`` by default, configurable): constant JSON responses that
perform no ERIE execution, make no adapter call, and carry no internal
state — a supervised process can distinguish liveness from MCP readiness
without touching the epistemic pipeline. The MCP SDK owns the session
manager and its lifespan; uvicorn (or whatever ASGI server the consumer
chooses) owns the socket and the process-serving lifecycle, including the
cap on graceful shutdown. :func:`run_http_server` sets an explicit bounded
cap by default; unbounded waits were empirically observed (OCME 022/024) to
let a vanished client's lingering stream hold shutdown open indefinitely.
Restart, supervision, and any kill-after-deadline policy belong to the
external process supervisor — ERIE stays a foreground process and never
daemonizes itself.

Operational observability (OCME 026) is a boundary of its own, kept strictly
outside epistemic meaning. On the HTTP transports the composed application
carries a thin pure-ASGI middleware that assigns each request an operational
correlation id and emits a small, bounded vocabulary of service events —
``http.request_started`` / ``http.request_completed`` around every HTTP
request (health probes included, at debug level, so probe traffic cannot
flood ordinary logs) and ``mcp.request_completed`` when the ``erie.ask`` tool
finishes, classified at its truthful owning layer (``ERIE_EXECUTION``) with
the bounded epistemic ``outcome`` (``answered`` | ``cannot_answer``). These
are operator signals only:

- an operational request id is generated per request (or a caller-supplied
  ``x-request-id`` is preserved only when it is already bounded and
  injection-safe: 1–128 characters of letters, digits, ``.``, ``_``, ``-``),
  echoed back on the response, and correlated into the events — it never
  enters :class:`~erie.execution.models.QuestionExecution`, any
  ``target_id``/``answer_id``/``trace_id``/``docket_id``, the adapter, or
  MCP session state;
- transport is the standard library's :mod:`logging` — logger
  ``erie.mcp`` — so the consumer owns handlers, format, destinations, and
  severity, exactly as any other library. ERIE never configures logging at
  import time, never touches the root logger, and emits nothing merely from
  being imported. Correlation context propagation through the SDK's
  worker-thread tool dispatch was measured (OCME 026) rather than assumed:
  the tool-level event carries the request id only when the dispatch
  framework actually provides it;
- the id is never reused from (and never mistaken for) an epistemic
  identity, a session id, or a credential subject;
- events carry bounded fields only (event, request_id, route, method,
  status_code, duration_ms, tool, outcome, outcome_layer). Question text,
  answer text, evidence excerpts, retrieval payloads, bearer credentials,
  and credential headers are never logged by this layer;
- there is deliberately no metrics endpoint, no counters registry, and no
  telemetry dependency: uvicorn's own logs remain the request/exception
  surface, and a metrics decision belongs to a future milestone with its
  own audit. Do not mistake this vocabulary for distributed tracing, APM,
  or a monitoring platform — it is none of them.

Service admission (OCME 029) is an optional operational boundary: passing a
positive ``execution_capacity`` caps concurrent ``execute_question`` paths
per server, and excess ``erie.ask`` calls are rejected at the tool boundary
with an MCP ``ToolError`` (``erie_mcp_execution_capacity``) — an operational
overload result, never an epistemic one. The default is ``None``, which
preserves the exact pre-029 behavior: ERIE installs no admission gate, the
dispatch framework's own semantics apply unchanged, and excess work queues
according to the underlying runtime (implicitly bounded by its thread
pool). Authentication rejects traffic before admission whenever the gate
is enabled, health routes never consume execution slots, abandoned client
work keeps its slot until its own bound completes, and rate limiting over
time remains a proxy/deployment concern.
"""

from __future__ import annotations

import importlib.metadata
import json
import logging
import re
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

from erie.mcp.projection import (
    QuestionExecutionView,
    project_execution,
)
from erie.target.retrieval import RetrievalAdapter

if TYPE_CHECKING:  # pragma: no cover - typing-only import
    from mcp.server.mcpserver import MCPServer as SDKServer
    from starlette.requests import Request
    from starlette.responses import JSONResponse

__all__ = [
    "create_http_app",
    "create_mcp_server",
    "run_http_server",
    "run_stdio_server",
]

# Operational observability owns exactly one logger name and no logging
# configuration: the consumer (or service runner) owns handlers, format,
# and severity. Library code only emits through this logger.
_LOGGER = logging.getLogger("erie.mcp")

# Operational request correlation. One id per HTTP request; a caller-supplied
# ``x-request-id`` is preserved only when it is already injection-safe.
_REQUEST_ID_HEADER = "x-request-id"
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_REQUEST_ID_VAR: ContextVar[str] = ContextVar("erie_mcp_request_id", default="")

# Service admission (OCME 029). An optional per-server execution gate at
# the narrowest boundary above ERIE execution (the ``erie.ask`` tool
# handler): a positive ``execution_capacity`` allows at most that many
# concurrent ``execute_question`` paths per server, and excess work is NOT
# accepted silently — it is rejected at the boundary with an MCP
# ``ToolError`` (is_error result, never an epistemic result), so overload
# is represented operationally instead of queueing invisibly inside the
# dispatch framework's thread pool. The default is ``None``: no ERIE-owned
# gate is installed, SDK/anyio behavior is unchanged, and excess work
# queues according to the underlying runtime — the exact pre-029 behavior.
# A positive integer explicitly enables ERIE admission. Rate limiting is
# deliberately absent: admission over time belongs to the proxy/deployment
# layer.
# The execution gate is a plain stdlib counting semaphore, created per
# server (a supervised deployment is one server per process): the tool body
# runs on dispatch-framework worker threads (any thread, any event loop),
# so the primitive must be thread- and loop-agnostic — an asyncio/anyio
# limiter binds lazily to the event loop that first touches it and fails
# when first touched inside a worker thread (measured on anyio 4.15.1).
# BoundedSemaphore makes the bound exact (a non-blocking acquire never
# overshoots) and flags double-release as a construction error. Creating it
# per server keeps admission scoped to that server's configured capacity
# with no shared module state to resize or race on.


def _new_request_id() -> str:
    """A fresh request-local operational correlation id (never an ERIE
    identity: it lives only inside the request's serving context)."""
    return uuid.uuid4().hex


def _safe_request_id(supplied: str | None) -> str:
    """Preserve a bounded, injection-safe caller id; otherwise generate one.

    Control characters, whitespace, header delimiters, non-ASCII, and
    oversized values are all rejected by the same deterministic rule —
    nothing arbitrary reaches logs or response headers.
    """
    if supplied is not None and _REQUEST_ID_PATTERN.fullmatch(supplied):
        return supplied
    return _new_request_id()


@contextmanager
def _request_scope(request_id: str) -> Iterator[str]:
    """Bind the request id to this async context for the request's lifetime.

    Reset on exit so no value can leak into the next request on the same
    worker. Concurrent requests run in distinct contexts and never share
    state.
    """
    token = _REQUEST_ID_VAR.set(request_id)
    try:
        yield request_id
    finally:
        _REQUEST_ID_VAR.reset(token)


def _operational_event(event: str, **fields: Any) -> None:
    """Emit one bounded structured operational event on the ``erie.mcp``
    logger (INFO by default).

    Fields are JSON-encoded with sorted keys so each line is a stable
    single-line record: control characters, newlines, and non-ASCII values
    are escaped by the encoder, and user-influenced values can never inject
    log structure. Only bounded, non-sensitive fields may be passed here.
    """
    record = json.dumps({"event": event, **fields}, sort_keys=True, default=str)
    _LOGGER.info("erie operational event: %s", record)


def _header_value(scope: dict[str, Any], name: bytes) -> str | None:
    """First ASGI request header matching ``name`` (bytes, lowercased)."""
    for key, value in scope.get("headers") or []:
        if key.lower() == name:
            decoded: str = value.decode("latin-1")
            return decoded
    return None


def _apply_operational_events(app: Any, *, debug_routes: tuple[str, ...]) -> Any:
    """Attach the operational-event middleware to the composed Starlette
    application: request-id correlation, response echo, and the
    ``http.request_started``/``http.request_completed`` event pair.

    This is a logging boundary, not a second HTTP architecture — the SDK's
    application remains the returned object (its routes, lifespan, and type
    are untouched); the middleware is pure ASGI and registered before the
    app starts. Requests to ``debug_routes`` (the health probes) start and
    complete at DEBUG level so ordinary probe traffic cannot flood an
    INFO-configured log.
    """
    app.add_middleware(
        _OperationalEventsMiddleware, debug_routes=debug_routes
    )
    return app


class _OperationalEventsMiddleware:
    """Pure-ASGI request-correlation and operational-event boundary.

    Purely observational: it never reads or modifies the request body, never
    alters routing, and its only protocol effect is adding the correlated
    ``x-request-id`` response header. Lifespan and non-HTTP scopes pass
    through uninstrumented.
    """

    def __init__(self, app: Any, *, debug_routes: tuple[str, ...] = ()) -> None:
        self.app = app
        self._debug_routes = frozenset(debug_routes)

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":  # lifespan and friends: pass through
            await self.app(scope, receive, send)
            return

        request_id = _safe_request_id(
            _header_value(scope, _REQUEST_ID_HEADER.encode("ascii"))
        )
        route = str(scope.get("path", ""))
        start = time.monotonic()  # service-level duration only
        debug = route in self._debug_routes
        level = logging.DEBUG if debug else logging.INFO
        _LOGGER.log(
            level,
            "erie operational event: %s",
            json.dumps(
                {"event": "http.request_started", "request_id": request_id, "route": route},
                sort_keys=True,
            ),
        )
        status: dict[str, int | None] = {"status": None}

        async def send_with_request_id(message: Any) -> None:
            if message["type"] == "http.response.start":
                status["status"] = message.get("status")
                message = {
                    **message,
                    "headers": list(message.get("headers", []))
                    + [
                        (
                            _REQUEST_ID_HEADER.encode("ascii"),
                            request_id.encode("ascii"),
                        )
                    ],
                }
            await send(message)

        try:
            with _request_scope(request_id):
                await self.app(scope, receive, send_with_request_id)
        finally:
            _LOGGER.log(
                level,
                "erie operational event: %s",
                json.dumps(
                    {
                        "event": "http.request_completed",
                        "request_id": request_id,
                        "route": route,
                        "status_code": status["status"],
                        "duration_ms": round(
                            (time.monotonic() - start) * 1000, 3
                        ),
                    },
                    sort_keys=True,
                ),
            )


def _erie_version() -> str:
    """The installed ERIE distribution version, for the MCP serverInfo."""
    try:
        return importlib.metadata.version("erie")
    except importlib.metadata.PackageNotFoundError:  # pragma: no cover - source runs
        return "0.0.0"


def create_mcp_server(
    adapter: RetrievalAdapter,
    *,
    token_verifier: Any | None = None,
    auth: Any | None = None,
    execution_capacity: int | None = None,
) -> SDKServer:
    """Create the ERIE MCP server bound to a consumer-supplied adapter.

    The adapter is the same seam proven by OCME 001–016: any object whose
    ``retrieve(step)`` returns candidates (or raises :class:`RetrievalError`)
    works. Provider construction stays outside ERIE.

    Service admission (OCME 029), opt-in: a positive ``execution_capacity``
    caps how many ``execute_question`` paths may run at once. Excess calls
    are rejected with an MCP ``ToolError`` (``erie_mcp_execution_capacity``)
    — an operational overload result, never an epistemic one; identities,
    evidence, and failures are untouched by capacity state. The default is
    ``None``: no ERIE-owned admission gate — the dispatch framework's own
    behavior (including its implicit thread-pool queueing) applies exactly
    as before 029. Rate limiting is deliberately absent
    (proxy/deployment-owned).

    Optional authentication (effective on the HTTP transports only; stdio
    serving is a local transport and performs no authentication): pass an
    official-SDK ``TokenVerifier`` (``mcp.server.auth.provider.TokenVerifier``)
    together with SDK ``AuthSettings`` (``mcp.server.auth.settings.AuthSettings``).
    The SDK then rejects unauthenticated/invalid HTTP requests with 401 before
    any tool can execute; ERIE adds no credential policy of its own — the
    verifier and its configuration are supplied explicitly by the consumer,
    and there is deliberately no default credential. The SDK validates the
    pairing (a ``token_verifier`` without ``auth`` raises ``ValueError``).

    Raises :class:`ImportError` when the optional MCP dependency is absent —
    the base ``erie`` install does not carry it; install ``erie[mcp]``.
    """
    if execution_capacity is not None and (
        isinstance(execution_capacity, bool)
        or not isinstance(execution_capacity, int)
        or execution_capacity <= 0
    ):
        raise ValueError("execution_capacity must be a positive integer.")

    try:
        from mcp.server.mcpserver import MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
    except ImportError as exc:  # pragma: no cover - exercised by the guard test
        raise ImportError(
            "erie.mcp requires the official MCP SDK; "
            'install it with the MCP extra: pip install "erie[mcp]"'
        ) from exc

    server = MCPServer(
        name="erie",
        version=_erie_version(),
        instructions=(
            "Evidence-grounded question answering. The erie.ask tool executes "
            "the full ERIE cognition path over the consumer-supplied evidence "
            "adapter and returns the epistemic result with deterministic "
            "identities: answered results carry supporting evidence; "
            "cannot-answer results preserve unresolved gaps and any provider "
            "failures, never fabricating support."
        ),
        token_verifier=token_verifier,
        auth=auth,
    )
    # Opt-in per-server execution gate (OCME 029): see the module-comment
    # block near ``_safe_request_id`` for why this primitive and scope. With
    # the default ``None`` no gate object is created at all.
    execution_gate: threading.BoundedSemaphore | None = (
        threading.BoundedSemaphore(execution_capacity)
        if execution_capacity is not None
        else None
    )

    @server.tool(
        name="erie.ask",
        title="Ask ERIE a question",
        description=(
            "Execute ERIE's evidence-grounded question path. Returns the "
            "epistemic result: state (answered | cannot_answer), the rendered "
            "text, deterministic answer/trace/docket identities, the evidence "
            "behind the answer, everything retrieval turned up, per-criterion "
            "support, unresolved gaps, and provider retrieval failures."
        ),
        structured_output=True,
    )
    def erie_ask(question: str) -> QuestionExecutionView:
        """One ERIE execution: question in, epistemic result out."""
        from erie.application import execute_question

        def _execute() -> QuestionExecutionView:
            execution = execute_question(question, adapter)
            view = project_execution(execution)
            # Bounded operator signal at the truthful owning layer: whether the
            # execution completed (and its epistemic state), never its payload.
            # The question text, answer text, evidence, and identities are
            # deliberately not logged. Correlation is included only when the
            # dispatch framework actually provides it (measured: anyio's
            # worker-thread dispatch copies the request context into the tool;
            # if a future SDK dispatch stops doing so, the field is simply
            # absent — never fabricated) and the outcome is classified at its
            # truthful owning layer.
            fields: dict[str, Any] = {
                "event": "mcp.request_completed",
                "tool": "erie.ask",
                "outcome": view["state"],
                "outcome_layer": "ERIE_EXECUTION",
            }
            request_id = _REQUEST_ID_VAR.get()
            if request_id:
                fields["request_id"] = request_id
            _operational_event(**fields)
            return view

        # Service admission (OCME 029): at most execution_capacity
        # execute_question paths at once; excess calls are rejected at this
        # boundary — an operational ToolError, never an epistemic result.
        # acquire_nowait makes the bound exact (no overshoot) and keeps the
        # release on the same dispatch task in all completion paths.
        if execution_gate is not None:
            capacity = execution_gate
            if not capacity.acquire(blocking=False):
                request_id = _REQUEST_ID_VAR.get()
                fields: dict[str, Any] = {
                    "event": "mcp.admission_rejected",
                    "tool": "erie.ask",
                    "execution_capacity": execution_capacity,
                }
                if request_id:
                    fields["request_id"] = request_id
                _operational_event(**fields)
                raise ToolError(
                    "erie_mcp_execution_capacity: the server is at its "
                    "configured concurrent-execution limit; the request was "
                    "not executed; retry later"
                ) from None
            try:
                return _execute()
            finally:
                capacity.release()
        return _execute()

    return server


def run_stdio_server(adapter: RetrievalAdapter) -> None:
    """Run the ERIE MCP server over stdio until stdin closes (blocking).

    This is the documented entry point for an MCP host: launch it, speak MCP
    over the process's stdio, and the server answers ``erie.ask`` calls until
    the host closes the stream.
    """
    create_mcp_server(adapter).run("stdio")


def _apply_health_routes(
    server: SDKServer,
    *,
    mcp_path: str,
    health_live_path: str | None,
    health_ready_path: str | None,
) -> None:
    """Register the minimal health routes (or none) and guard path
    collisions. Shared by :func:`create_http_app` and
    :func:`run_http_server` so the app-construction and process-runner
    paths expose the identical service surface."""
    if mcp_path in (health_live_path, health_ready_path):
        raise ValueError(
            f"health path {mcp_path!r} collides with the MCP path; "
            "the MCP route is registered first and would shadow the "
            "health route — choose a distinct path."
        )

    def _health(request: Request) -> JSONResponse:
        from starlette.responses import JSONResponse

        return JSONResponse({"status": "ok"})

    # Registered before the app is built: the SDK snapshots its custom
    # routes when streamable_http_app() composes the Starlette app.
    for route in (
        (health_live_path, "erie.health.live"),
        (health_ready_path, "erie.health.ready"),
    ):
        if route[0] is not None:
            server.custom_route(route[0], methods=["GET"], name=route[1])(
                _health
            )


def _build_http_app(
    adapter: RetrievalAdapter,
    *,
    mcp_path: str,
    json_response: bool,
    token_verifier: Any | None,
    auth: Any | None,
    health_live_path: str | None,
    health_ready_path: str | None,
    execution_capacity: int | None,
) -> Any:
    """Compose the shared HTTP surface once for both public entry points:
    the ERIE MCP server, the optional health routes, the SDK's Streamable
    HTTP application, and the operational-event boundary on top."""
    server = create_mcp_server(
        adapter,
        token_verifier=token_verifier,
        auth=auth,
        execution_capacity=execution_capacity,
    )
    _apply_health_routes(
        server,
        mcp_path=mcp_path,
        health_live_path=health_live_path,
        health_ready_path=health_ready_path,
    )

    try:
        app = server.streamable_http_app(
            streamable_http_path=mcp_path, json_response=json_response
        )
    except ImportError as exc:
        raise ImportError(
            "erie.mcp HTTP transport requires the official MCP SDK's HTTP "
            'stack (starlette/uvicorn); install it with: pip install "erie[mcp]"'
        ) from exc

    # Operational events wrap the whole HTTP surface (MCP, health, and the
    # SDK's own routes) so every request carries the correlation id.
    debug_routes = tuple(
        path
        for path in (health_live_path, health_ready_path)
        if path is not None
    )
    return _apply_operational_events(app, debug_routes=debug_routes)


def create_http_app(
    adapter: RetrievalAdapter,
    *,
    mcp_path: str = "/mcp",
    json_response: bool = False,
    token_verifier: Any | None = None,
    auth: Any | None = None,
    health_live_path: str | None = "/health/live",
    health_ready_path: str | None = "/health/ready",
    execution_capacity: int | None = None,
) -> Any:
    """Build the ERIE MCP server as a Streamable HTTP ASGI application.

    Reuses :func:`create_mcp_server` unchanged — identical tool schema,
    provider injection, projection, identity and failure handling; only the
    transport boundary differs. The returned Starlette app's lifespan runs
    the SDK's HTTP session manager, so it must be served inside its lifespan
    (any ASGI server does this; see :func:`run_http_server` for the bundled
    development/process runner).

    This function binds nothing and owns no socket: application construction
    is separated from serving. ``mcp_path`` selects the MCP endpoint path;
    ``json_response=True`` switches the SDK from SSE framing to plain JSON
    responses for non-streaming consumers.

    Optional authentication (see :func:`create_mcp_server`): pass an
    official-SDK ``TokenVerifier`` plus ``AuthSettings`` and the SDK wraps
    the MCP endpoint with its bearer-token requirement — unauthenticated or
    invalid requests are rejected with 401 before ``erie.ask`` can execute.
    Omitting both keeps the proven unauthenticated loopback behavior, which
    remains a local/integration capability only. There is no default
    credential; authentication configuration is always explicit.

    Service health: ``health_live_path`` / ``health_ready_path`` register two
    minimal operational routes (pass ``None`` for either to omit it). Liveness
    means the serving process and event loop are up; readiness means the ASGI
    app has finished startup — its lifespan (the SDK's session manager) has
    run — so MCP traffic may be attempted. Both return the constant body
    ``{"status": "ok"}`` and nothing else. They perform no ERIE execution,
    make no adapter call, create no session, touch no evidence, and reveal no
    internal state; a probe failure therefore says nothing about any question,
    provider, or future answer. Like the SDK's own custom-route mechanism
    these routes are exempt from the bearer-token *requirement* (a health
    check must not need a credential); when authentication is configured, a
    request presenting an *invalid* bearer token is still rejected app-wide
    by the SDK's authentication middleware (SDK-owned behavior), and the
    probe response body deliberately carries nothing sensitive regardless.
    Registering a health path equal to ``mcp_path`` raises ``ValueError`` —
    the SDK registers the MCP route first and would silently shadow the
    health route, so the collision fails construction instead.

    Operational events: the returned application carries the request-
    correlated event middleware described in this module's docstring — one
    generated (or validated caller-supplied) ``x-request-id`` per request,
    echoed on the response and correlated into bounded ``http.*`` events on
    the ``erie.mcp`` logger, with health-probe completions logged at DEBUG.
    These events are operational signals only and never touch epistemic
    execution or its identities.

    Service admission (``execution_capacity``) is identical to
    :func:`create_mcp_server` — the tool boundary rejects excess calls with
    an MCP ``ToolError`` before any execution begins, whatever ASGI server
    serves the returned application.

    Raises :class:`ImportError` when the optional MCP dependency is absent —
    install ``erie[mcp]`` (the SDK bundles its own HTTP serving stack).
    """
    return _build_http_app(
        adapter,
        mcp_path=mcp_path,
        json_response=json_response,
        token_verifier=token_verifier,
        auth=auth,
        health_live_path=health_live_path,
        health_ready_path=health_ready_path,
        execution_capacity=execution_capacity,
    )


def run_http_server(
    adapter: RetrievalAdapter,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    mcp_path: str = "/mcp",
    json_response: bool = False,
    token_verifier: Any | None = None,
    auth: Any | None = None,
    graceful_shutdown_timeout: int | None = 5,
    health_live_path: str | None = "/health/live",
    health_ready_path: str | None = "/health/ready",
    execution_capacity: int | None = None,
) -> None:
    """Serve the ERIE MCP ``erie.ask`` tool over Streamable HTTP (blocking).

    The process-runner counterpart of :func:`create_http_app`: same server,
    SDK-owned serving (uvicorn), blocks until interrupted. ``host`` defaults
    to loopback on purpose — exposing ERIE on an external interface is a
    deliberate consumer decision made by passing ``host`` explicitly, never
    an accident of the default. HTTP transport is a local/integration
    transport proof; it carries no authentication layer unless a SDK
    ``TokenVerifier`` and ``AuthSettings`` are passed explicitly (see
    :func:`create_mcp_server`), and even then it is an authenticated
    loopback/integration boundary, not a proven public-internet deployment
    (no TLS, no transport confidentiality claim).

    ``graceful_shutdown_timeout`` (seconds) bounds how long the serving
    layer waits for in-flight work on shutdown; the default keeps the proven
    bounded-shutdown behavior (a vanished client's lingering SSE stream
    otherwise holds the graceful wait open indefinitely). The installed
    SDK's own streamable-http runner does not expose this cap (verified on
    mcp 2.2.0: only its SSE runner forwards it), so this runner owns the
    uvicorn configuration directly — same SDK app, same session-manager
    lifespan, plus the explicit bound. In-flight synchronous adapter work
    that has not finished when the deadline expires is not cancelled by
    anyone — the process exits and the supervisor owns what happens next;
    consumer adapters remain responsible for their own bounds. Pass
    ``None`` to restore the SDK's unbounded wait. The process stays
    foreground-owned: restart, supervision, and forced termination after
    the deadline are external-supervisor concerns, never ERIE's.

    ``health_live_path`` / ``health_ready_path`` register the same minimal
    health routes as :func:`create_http_app` (pass ``None`` for either to
    omit them; a collision with ``mcp_path`` raises ``ValueError``).

    Operational events and logging ownership: the served application carries
    the request-correlated event boundary described in
    :func:`create_http_app` and the module docstring (``erie.mcp`` logger,
    bounded vocabulary, health probes at DEBUG). This runner intentionally
    does not configure logging handlers or the root logger: uvicorn configures
    its own logging, and handlers, formats, destinations, and severities for
    ERIE's events belong to the consumer — exactly as for any library.

    Service admission (``execution_capacity``) is identical to
    :func:`create_mcp_server`; see :func:`create_http_app`.
    """
    # Application construction first: a missing SDK fails here with the
    # transport-worded error before any serving is attempted.
    app = _build_http_app(
        adapter,
        mcp_path=mcp_path,
        json_response=json_response,
        token_verifier=token_verifier,
        auth=auth,
        health_live_path=health_live_path,
        health_ready_path=health_ready_path,
        execution_capacity=execution_capacity,
    )
    try:
        import uvicorn
    except ImportError as exc:
        raise ImportError(
            "erie.mcp HTTP serving requires the official MCP SDK's HTTP "
            'stack (starlette/uvicorn); install it with: pip install "erie[mcp]"'
        ) from exc
    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="info",
        timeout_graceful_shutdown=graceful_shutdown_timeout,
    )
    uvicorn.Server(config).run()
