"""MCP package boundary — the active MCP runtime.

ERIE's MCP runtime is built on the official SDK (``mcp`` 2.x). The SDK owns
transport, protocol, and serialization semantics; this package owns the
ERIE-side composition:

- :func:`create_mcp_server` — bind the application boundary to an MCP server
  (the consumer supplies the retrieval adapter);
- :func:`run_stdio_server` — serve ``erie.ask`` over stdio until the host
  closes the stream;
- :func:`create_http_app` — the same server as a Streamable HTTP ASGI
  application (binds nothing; the consumer or an ASGI server owns the socket);
- :func:`run_http_server` — the process runner for that app, loopback by
  default, with an explicitly bounded graceful-shutdown deadline;
- ``/health/live`` and ``/health/ready`` — minimal operational health routes
  registered by :func:`create_http_app` (configurable/omittable): constant
  responses with no execution, no adapter call, no session, and no internal
  state — a supervised process can be probed for liveness and readiness
  without touching the epistemic pipeline;
- request-correlated operational events on the ``erie.mcp`` logger — the
  HTTP transports emit a small, bounded event vocabulary (request start and
  completion with status and monotonic duration; the tool outcome classified
  at its owning layer; operational admission rejections) with a per-request
  correlation id that is validated, echoed on responses, and never placed
  into epistemic execution, identities, or credential handling. The consumer
  owns logging handlers and severities; there is deliberately no metrics
  endpoint and no telemetry dependency.
- service admission (OCME 029), opt-in — a positive ``execution_capacity``
  allows at most that many ``execute_question`` paths per server; excess
  ``erie.ask`` calls are rejected at the tool boundary with an MCP
  ``ToolError`` (``erie_mcp_execution_capacity``) — an operational overload
  result, never an epistemic one. The default ``None`` preserves the exact
  pre-029 behavior: no ERIE-owned gate, dispatch-framework semantics
  unchanged, excess work queues per the underlying runtime. When enabled:
  authentication rejects before admission; health routes never consume
  execution slots; abandoned client work keeps its slot until its own bound
  completes; rate limiting over time belongs to the proxy/deployment layer.
- :func:`project_execution` with the ``QuestionExecutionView``,
  ``EvidenceView``, and ``CriterionSupportView`` result types — the
  structured projection that carries ERIE's epistemic state and
  deterministic identities across the wire unchanged, identically over
  stdio and Streamable HTTP.

These four runtime functions plus the projection are the primary MCP
integration surface: new integrations must use them (with a consumer-supplied
:class:`~erie.target.retrieval.RetrievalAdapter`).

Legacy contracts: the ``MCPTransport``, ``MCPServer``, and ``MCPClient``
names below are deprecated legacy ABCs from ``erie.api.mcp``, re-exported
only so historical imports keep resolving. They do not participate in this
runtime — the SDK's own classes provide transports and servers — and they
are eligible for removal in a future breaking release. See
:mod:`erie.api.mcp`.
"""

from erie.api.mcp import MCPClient, MCPServer, MCPTransport
from erie.mcp.projection import (
    CriterionSupportView,
    EvidenceView,
    QuestionExecutionView,
    project_execution,
)
from erie.mcp.server import (
    create_http_app,
    create_mcp_server,
    run_http_server,
    run_stdio_server,
)

# Legacy compatibility re-exports (deprecated; see erie.api.mcp).
__all__ = [
    "MCPClient",
    "MCPServer",
    "MCPTransport",
    # Active MCP runtime (primary surface).
    "CriterionSupportView",
    "EvidenceView",
    "QuestionExecutionView",
    "create_http_app",
    "create_mcp_server",
    "project_execution",
    "run_http_server",
    "run_stdio_server",
]

# Runtime note: restart, supervision, and process lifecycle beyond the
# bounded graceful shutdown belong to the external process supervisor.
# ERIE stays a foreground process; it never daemonizes or restarts itself.
#
# Runtime note (OCME 029): service admission is opt-in — a positive
# execution_capacity installs a per-server execution gate at the erie.ask
# tool boundary; the default None preserves the exact pre-029 behavior
# (no ERIE gate; dispatch-framework queueing unchanged). When enabled,
# overload is an operational ToolError, never an epistemic result;
# authentication rejects before admission; health routes never consume
# slots; abandoned client work keeps its slot until its own bound
# completes. Rate limiting over time belongs to the proxy/deployment layer.
