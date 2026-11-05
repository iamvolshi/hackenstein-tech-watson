# ERIE MCP configuration reference

The complete list of deployment-relevant settings, each with its owner,
its type, its default, and where it is set. Anything not listed here does
not exist as a setting — there are no speculative surfaces, no environment
variables, and no hidden files. Companion runbook:
[`operations.md`](operations.md).

## `run_http_server(adapter, *, ...)` — the process runner

Composes the service and serves it in the foreground (blocking). All
keyword-only.

| Setting | Type | Default | Owner | Notes |
|---|---|---|---|---|
| `host` | `str` | `"127.0.0.1"` | Consumer (loopback default is ERIE policy) | external binding is always a deliberate decision |
| `port` | `int` | `8000` | Consumer | `0` = OS-chosen; uvicorn publishes the concrete port on its own stream |
| `mcp_path` | `str` | `"/mcp"` | Consumer | taken verbatim; must start with `/`; no normalization |
| `json_response` | `bool` | `False` | Consumer | SSE framing (default) vs plain JSON responses (SDK-owned) |
| `token_verifier` | SDK `TokenVerifier \| None` | `None` | Consumer | must be paired with `auth`; unpaired → `ValueError` |
| `auth` | SDK `AuthSettings \| None` | `None` | Consumer | `None` + `None` = proven unauthenticated loopback |
| `execution_capacity` | `int \| None` | `None` | Consumer | opt-in execution gate at the `erie.ask` boundary; a positive integer admits at most that many concurrent executions and excess calls get operational `ToolError` `erie_mcp_execution_capacity`; the default `None` preserves pre-029 behavior (no ERIE gate; dispatch-framework queueing unchanged); rate limiting stays proxy/deployment-owned |
| `graceful_shutdown_timeout` | `int \| None` | `5` | Consumer (default is ERIE policy) | seconds; `None` restores the SDK's unbounded wait (discouraged) |
| `health_live_path` | `str \| None` | `"/health/live"` | ERIE default, consumer-tunable | `None` omits the route |
| `health_ready_path` | `str \| None` | `"/health/ready"` | ERIE default, consumer-tunable | `None` omits the route |

## `create_http_app(adapter, *, ...)` — the ASGI application

Same settings as the runner except it binds nothing: no `host`/`port`, and
no `graceful_shutdown_timeout` — the socket, its bind, and the graceful
bound belong to whichever ASGI server the consumer starts. The consumer's
server must run the app inside its lifespan (the SDK's session manager).

## `create_mcp_server(adapter, *, token_verifier=None, auth=None)`

Transport-free server construction: adapter injection plus the optional
consumer-supplied credential policy. Raises `ImportError` without the
`erie[mcp]` extra.

## `run_stdio_server(adapter)`

The entire stdio configuration surface is the adapter. No host, port, path,
auth, timeout, or logging settings exist for stdio; it serves until stdin
closes.

## Fixed policy (not configurable — by evidence, not omission)

| Policy | Value | Owner |
|---|---|---|
| request-id validation | 1–128 chars of `A-Za-z0-9._-` | ERIE (OCME 026 rule) |
| request-id generation | `uuid4().hex` | ERIE |
| health response body | constant `{"status": "ok"}` | ERIE |
| tool name and schema | `erie.ask`, one `question` string | ERIE |
| uvicorn lifecycle log level | `"info"` on the runner's config | ERIE (passed explicitly) |
| MCP route registration order | MCP first, then custom routes | MCP SDK |
| bearer 401 semantics | before any tool execution | MCP SDK |
| forwarded-header trust | none | ERIE (headers never influence authorization) |
| proxy-header / trusted-proxy / TLS config passed to uvicorn | none | ERIE (serving-stack defaults govern: `proxy_headers` on, trusted `127.0.0.1,::1`, `ssl_*` unset — see `operations.md` §7) |
| non-loopback bind classification | unsupported without an authenticated boundary behind trusted TLS | ERIE documentation (binding beyond loopback is an explicit exposure decision; no runtime guard exists) |

## Explicitly absent

No environment variables, no `.env`/config-file loading, no config object,
no registry of deployments, no metrics endpoint, no secret store, no
daemonize/self-restart options, no TLS options, no per-tenant settings.
Their absence is deliberate and tested
(`tests/test_mcp/test_operator_config.py`).

## Contradictions found during the OCME 027 audit

None. Every documented default matches the audited signatures and behavior;
no documented setting was found to have a second, competing source.
