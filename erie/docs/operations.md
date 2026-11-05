# Operating ERIE's MCP service — runbook and ownership contract

This is the operator contract formalized by OCME 027: who owns each setting,
where every value comes from, and how to launch the service with nothing
hidden. It complements [`configuration.md`](configuration.md) (the settings
reference). It is deliberately not a deployment system: no configuration
framework, no environment-variable convention, no daemon manager.

The one-sentence contract:

> **Every deployment setting enters ERIE as an explicit function argument;
> everything else belongs to the consumer, the SDK, uvicorn, the supervisor,
> or a reverse proxy — and each setting has exactly one owner.**

## 1. Ownership map

| Setting | Owner | Notes |
|---|---|---|
| adapter (evidence provider) | **Consumer** | injected into every entry point; ERIE owns the `RetrievalAdapter` protocol only |
| credential policy (verifier) | **Consumer** | an official-SDK `TokenVerifier` passed explicitly; no default exists |
| `AuthSettings` | **Consumer** (validated by the MCP SDK) | SDK rejects an unpaired verifier at construction |
| secrets/tokens | **Consumer / deployment** | ERIE never owns, defaults, loads, persists, or logs one |
| host | **Consumer** (argument) | ERIE's default is loopback `127.0.0.1`; exposure is a deliberate decision |
| port | **Consumer** (argument) | `0` = OS-chosen; uvicorn publishes the concrete port |
| MCP path | **Consumer** (argument) | taken verbatim; must start with `/` |
| health paths | **ERIE** (argument with default) | `/health/live`, `/health/ready`; omittable; collision fails construction |
| logging handlers/format/destination/severity | **Consumer** | ERIE emits on the stdlib logger `erie.mcp` and configures nothing |
| request-id policy | **ERIE** | fixed validation/generation/echo rule (OCME 026 semantics) |
| graceful-shutdown bound | **ERIE** (argument, default 5 s) | applied to the uvicorn config ERIE constructs in `run_http_server` |
| uvicorn lifecycle logging | **Uvicorn** | its own configured stream; ERIE never reroutes it |
| wire protocol / framing / 401 semantics | **MCP SDK** | JSON-RPC, sessions, bearer requirement |
| socket bind and serving loop | **Uvicorn** (via `run_http_server`) or the consumer's ASGI server (via `create_http_app`) | never both |
| restart policy, kill-after-deadline, stdout/stderr capture | **Supervisor** | ERIE is a foreground process and never daemonizes |
| TLS termination, public exposure, forwarded-header trust | **Reverse proxy / TLS boundary** | see §7 |

No setting belongs to two layers. The one deliberate split is documented:
with `create_http_app`, the **consumer's ASGI server** owns the socket; with
`run_http_server`, **ERIE's runner** constructs the uvicorn config (loopback
default, graceful bound) and uvicorn owns the socket. It is one or the other
per launch, never a blend.

## 2. Where values come from (precedence)

For every setting ERIE reads, there is exactly one source — the function
argument — with a documented default. Verified across the runtime (and pinned
by `tests/test_mcp/test_operator_config.py`):

```text
explicit function argument  →  ERIE's documented default
```

There are no competing layers: ERIE reads no environment variables, no `.env`
files, no config files, no registry, no cwd-relative state. The MCP SDK and
uvicorn have their own internal defaults, but ERIE does not forward or
translate them — settings ERIE passes explicitly (host, port, graceful
timeout, log level `"info"` for uvicorn's lifecycle stream) always win over
the framework default precisely because ERIE passes them. If a setting does
not appear as an argument (request-id pattern, health response body, tool
schema), it is fixed policy, not configurable; do not look for a knob.

## 3. Environment variables

**None.** As of OCME 027, `src/erie` performs zero `os.environ`/`getenv`
reads and loads no dotenv files — verified by repository search and pinned by
a test that fails if a read ever appears. There are deliberately no
`ERIE_HOST`, `ERIE_PORT`, `ERIE_LOG_LEVEL`, `ERIE_TOKEN`, or `ERIE_CONFIG`
variables; the function signature is the entire configuration surface. A
test-only exception exists in the test suite itself (harness workers receive
`PYTHONPATH` so a source checkout can run from a subprocess; that is the
test harness, never ERIE).

## 4. Secrets

Authentication secrets are consumer/deployment property. ERIE:

- has **no** hard-coded or default credential of any kind;
- loads **no** credential implicitly (no cwd scan, no `.env`, no keyfile);
- never writes a secret to disk, never logs one (single-line JSON encoding
  plus bounded event fields make accidental inclusion a construction error),
  and never places one in semantic execution state or deterministic
  identities.

The verifier you pass may internally read the deployment's secret store —
that code is yours, outside ERIE.

## 5. Launch contract

A reproducible launch needs exactly these ten facts, none machine-specific:

| Fact | Value |
|---|---|
| Python executable | any CPython ≥ 3.11 (the operator's choice) |
| ERIE distribution | `pip install "erie[mcp]"` (wheel; no source checkout) |
| consumer adapter | the consumer's `RetrievalAdapter` implementation |
| host | `run_http_server(..., host=...)`, default `127.0.0.1` |
| port | `run_http_server(..., port=...)`, default `8000`; `0` = OS-chosen |
| MCP path | `run_http_server(..., mcp_path=...)`, default `/mcp` |
| health paths | `/health/live`, `/health/ready` by default (arguments) |
| authentication | none unless the consumer passes verifier + `AuthSettings` |
| graceful-shutdown bound | `graceful_shutdown_timeout`, default 5 s; `None` = unbounded |
| logging | consumer configures handlers for logger `erie.mcp`; uvicorn logs its lifecycle at its own `info` level |

No hidden cwd requirement, no `PYTHONPATH` mutation, no editable install, no
machine-specific temp path, no implicit `.env` — the clean-install operator
proof runs the service from two unrelated working directories with
`PYTHONPATH` unset. The first-party example is
[`examples/operator_service.py`](../examples/operator_service.py):
`python operator_service.py --port 8800 --store evidence.json`.

## 6. Restart, exit, and process death

- **Restart owner: the supervisor.** ERIE never restarts itself and provides
  no watch-loop. A fresh process rebinds and reproduces deterministic
  identities for identical inputs (proven OCME 025); MCP and auth sessions
  do not survive restarts.
- **Clean exit:** graceful signal (SIGINT/CTRL_BREAK-equivalent) → bounded
  drain → process exit. On Windows, uvicorn re-raises the captured signal
  after a clean shutdown, so the observed code is the platform's
  signal-convention value (3), not 0 — this is uvicorn-owned convention,
  recorded truthfully rather than normalized.
- **Signal-driven exit** is the supported stop path; **forced termination**
  (kill) is the supervisor's decision, losing in-flight work truthfully.
- **Startup failure** (occupied port, unresolvable host): the listener never
  opens, the application shuts down, the process exits nonzero. Fails closed.
- **No portable numeric-code claim:** ERIE adds no exit-code policy of its
  own; codes beyond "nonzero on startup failure" are owned by uvicorn's
  conventions and the supervisor's interpretation. Do not build automation
  on specific code values.

## 7. Exposure policy and trust boundaries (TLS, public bind, proxy trust)

### Public-bind policy

The default bind is loopback `127.0.0.1` and stays that way. Binding beyond
loopback is an **explicit exposure decision**, not a normal default — it is
always made by the consumer passing `host=` deliberately, never by accident
of a default. Measured classification of bind values:

| Bind | Classification |
|---|---|
| `127.0.0.1` / `::1` | loopback: the proven integration surface; unauthenticated operation is a supported local capability |
| private/non-loopback interface (e.g. LAN IP) | **unsupported without an authenticated boundary**; legitimate only inside a trusted private transport where the network itself is the access-control decision |
| `0.0.0.0` / `::` (all interfaces) | **unsupported without an authenticated boundary behind trusted TLS termination**; the strongest form of explicit exposure |

ERIE stays mechanically permissive (any `host` value is accepted) — no
exposure-guard flag exists. This is a measured decision, not an omission:
the loopback default already prevents accidental exposure (exposure requires
a deliberate argument), and a refusal would break the proven equivalence
between `create_http_app` and `run_http_server` (the app builder takes no
host at all) as well as legitimate private-boundary deployments. What ERIE
refuses to do is present non-loopback operation as safe by itself — see the
unsafe-combination matrix below.

### Unsafe-combination matrix

| Combination | Classification |
|---|---|
| Loopback + no auth | supported local/integration mode |
| Loopback + auth (consumer verifier + `AuthSettings`) | supported authenticated local mode |
| Non-loopback + no auth | **unsupported/unsafe** — ERIE must not present unauthenticated non-loopback HTTP as a safe supported deployment mode |
| Non-loopback + auth + plaintext transport | **unsupported/unsafe for untrusted networks** — bearer authentication without transport confidentiality does not make an untrusted-network deployment secure (tokens are observable on the wire; replay is trivial) |
| Non-loopback + auth + trusted external TLS termination | the only classified path toward production exposure — and even then ERIE makes no public-deployment claim (hardening, rate limiting, and boundary hygiene remain external, unproven) |

### Plaintext bearer-token rule

Bearer authentication over plain HTTP protects against *unauthenticated*
misuse on the local hop, not against an untrusted network: tokens are not
confidential in transit. ERIE supports authenticated HTTP on loopback, on a
trusted private transport, and as the upstream of a trusted reverse proxy
that terminates TLS — and calls none of these production-safe for untrusted
networks. No ERIE documentation implies otherwise.

### TLS boundary

TLS termination remains external to ERIE. The installed serving stack owns
TLS configuration surface (`uvicorn.Config` `ssl_*` parameters); ERIE passes
none, exposes none, and adds no certificate management, SSL contexts, or
HTTPS runner parameters. Whoever terminates TLS — a reverse proxy or a
consumer-configured uvicorn — owns certificates and the proxy-to-ERIE hop.
ERIE makes no plain-HTTP-internet-safe claim.

### Proxy trust (measured on the installed stack)

- uvicorn's `proxy_headers` is **enabled by default**; the default trusted
  proxy set is loopback (`127.0.0.1,::1`, overridable by the
  `FORWARDED_ALLOW_IPS` environment variable — a uvicorn-owned layer). ERIE
  passes neither value, so these defaults govern ERIE's runner; a consumer
  with its own ASGI/uvicorn configuration owns them there.
- For requests from a **trusted** peer, uvicorn rewrites `request.client`
  (from `X-Forwarded-For`) and `scheme` (from `X-Forwarded-Proto`). RFC 7239
  `Forwarded:` is consumed by nothing in the stack.
- ERIE consumes none of it: no forwarded value, client address, scheme, or
  `Host` influences authentication, authorization, execution, logging
  events, or deterministic identities. **Forwarded identity is never
  authentication** — there is no IP-based authorization to bypass.
- Direct-listener bypass: when a reverse proxy enforces authentication, the
  ERIE listener itself must not be separately reachable from untrusted
  networks — anyone who can reach the listener directly can present their
  own credentials (or none, if none are configured) without the proxy.
  Keeping the listener on loopback or a private hop is the consumer's
  network decision.

### SDK transport security (Host/Origin validation)

The MCP SDK (mcp 2.2.0, the installed version) ships DNS-rebinding
protection and enables it automatically for loopback-host apps — every ERIE
HTTP app includes it. Measured behavior: a non-loopback `Host` is rejected
**421** (with a valid bearer) or **401** (authentication is evaluated
before transport security, so a missing/invalid credential rejects first);
a hostile `Origin` is rejected **403**; non-JSON POST bodies are rejected
**400**; request bodies are capped at 4 MiB. Two truthful caveats: the
loopback `Host` allowlist is anti-DNS-rebinding protection for browser
contexts, **not** a bind-exposure control (a remote client can trivially
send `Host: 127.0.0.1`); and ERIE never consumes the validated values for
any decision.

### Health exposure

The health routes answer unauthenticated by design (a probe must not need a
credential). They reveal only the constant `{"status": "ok"}` — no
execution, no adapter call, no internal state — so exposing them alongside
the service adds no new information. If a deployment must keep even the
service's existence private, that filtering belongs to the network/proxy
layer, not to ERIE.

## 8. Capacity, admission, and overload

### Admission point and ordering

Admission sits at the narrowest boundary above ERIE execution — the
`erie.ask` tool handler. The measured ordering is:

```text
HTTP request → authentication (SDK) → protocol validation (SDK)
→ service admission (erie.ask) → execute_question → RetrievalAdapter
```

Authentication rejections consume **zero execution slots**; requests that
never reach a valid tool call spend no execution capacity; health probes
never pass the gate.

### The execution gate (opt-in)

A positive `execution_capacity` allows at most that many
`execute_question` paths per server (argument on `create_mcp_server` /
`create_http_app` / `run_http_server`). The default is **`None` — no
ERIE-owned gate**: the dispatch framework's own semantics apply unchanged
(excess work queues according to the underlying runtime, implicitly bounded
by its measured thread capacity — anyio 4.15.1 default thread-limiter
`total_tokens == 40`), exactly as before OCME 029. A positive integer
explicitly enables ERIE admission. When enabled, the gate is a plain stdlib
counting semaphore per server: the tool body runs on dispatch worker
threads, so the primitive must be thread- and loop-agnostic (an anyio
`CapacityLimiter` binds lazily to the first event loop that touches it and
fails from a worker thread — measured). The bound is exact (non-blocking
acquire, no overshoot) and release is guaranteed on every completion path:
answered, cannot-answer, provider failure, adapter crash, and cancellation
at the shutdown deadline.

### Overload (when admission is enabled)

Excess authenticated requests are rejected at the tool boundary with the
bounded operational error `erie_mcp_execution_capacity` — an MCP `is_error`
tool result, **never an epistemic result**: no adapter call, no
`QuestionExecution`, no identities, no evidence surface for the rejected
request. The correlation id of the rejected request is preserved on its
operational event (`mcp.admission_rejected`). Operators should treat the
rejection as retry-later backpressure, not as an ERIE conclusion about the
question. Without a positive `execution_capacity`, overload instead queues
per the dispatch framework's own semantics — pre-029 behavior.

### Client aborts and capacity

Client disconnect does not free the execution slot: abandoned synchronous
work keeps its slot until its own bound completes (the OCME 022 truth has
an explicit capacity consequence). ERIE never cancels adapter work and
never returns a slot for work still running.

### Health under saturation

The health routes never consume execution slots and stay available while
execution is fully saturated. Readiness policy (deliberate): health
reflects serving/protocol availability — the process and app lifespan are
up — not execution occupancy; temporary saturation does not flip liveness
or readiness false. Probes reveal only the constant `{"status": "ok"}`.

### Rate limiting

None in ERIE. Concurrency limiting (maximum simultaneous work) and rate
limiting (maximum admission over a time window) are different controls;
ERIE owns only the former, opt-in via `execution_capacity`. Rate
limiting, quotas, and burst control belong to the proxy/deployment layer.

### Connection and session resources

The execution gate does not protect the outer resource layers: TCP
accept/backlog/keepalive are uvicorn's (`limit_concurrency` unbounded by
default, backlog 2048, keepalive 5 s); MCP sessions are the SDK's (max
10,000, 30-minute idle timeout, 4 MiB request-body cap); connection
flooding is absorbed (or not) by those layers and the network path. That
remaining denial-of-service boundary stays deployment-owned — one more
reason exposure beyond a trusted boundary requires the proxy/TLS
architecture of §7.

## 9. Logging ownership (pinned)

- ERIE emits exclusively through stdlib logger **`erie.mcp`** — one bounded
  JSON event vocabulary (`http.request_started`, `http.request_completed`,
  `mcp.request_completed`; health probes at DEBUG).
- ERIE never calls `logging.basicConfig`, never touches the root logger,
  installs no handler, and emits nothing from being imported.
- The **consumer** owns handlers, format, destination, and severity.
- **Uvicorn** owns its lifecycle stream (startup/bind/shutdown lines). Its
  in-worker `dictConfig` resets rerouting attempts, so capture its
  stdout/stderr supervisor-style instead of rerouting it.

## 10. Request correlation ownership (pinned)

The HTTP middleware (ERIE-owned) validates/generates the operational
`x-request-id`, echoes it on responses, and correlates it into events. The
consumer owns where events are sent. The id is **operational metadata
only** — never an epistemic identity, user identity, tenant, or security
principal; it never enters `QuestionExecution`, `target_id`/`answer_id`/
`trace_id`/`docket_id`, the adapter, or session state. OCME 026 semantics
are unchanged by 027.

## 11. Health configuration ownership (pinned)

`/health/live` and `/health/ready` are ERIE-owned defaults, consumer-tunable
via arguments (or omittable with `None`). They were made configurable in
OCME 025 for path-collision avoidance under proxies; there is no evidence
for a further need (no per-deployment probe conventions required), so the
default PM position stands: no additional health configurability. Bodies are
constant `{"status": "ok"}` — no execution, no adapter call, no state.
Collision with `mcp_path` fails construction loudly.

## 12. Invalid configuration — fails closed, always

| Invalid input | Behavior |
|---|---|
| `token_verifier` without `auth` | `ValueError` at construction (SDK pairing rule); no adapter call, no listener |
| health path == `mcp_path` | `ValueError` at construction (both entry points); nothing shadowed |
| malformed MCP path (relative/empty/traversal) | `AssertionError` at construction (SDK/Starlette routing contract); ERIE does **not** normalize or repair paths |
| unresolvable host | bind fails (`getaddrinfo`), app shuts down, process exits nonzero, **no listener** |
| port already occupied | bind fails, same fail-closed path (proven OCME 025), supervisor sees nonzero exit |
| graceful timeout `None` | legal but discouraged: unbounded wait restored (SDK behavior) |

In every case no execution is entered, no session is created, and no
listener is left behind.

## 13. Configuration determinism

The epistemic result is a function of the question and the evidence — never
of the deployment. Measured identical identities across: different ports,
different MCP paths, different request ids (present/absent), different
logging destinations/severities, fresh processes, and unrelated working
directories (with `PYTHONPATH` unset). Stdio takes no deployment settings at
all (`run_stdio_server(adapter)` is its entire signature) and behaves
identically. The base `erie` package carries no MCP/uvicorn/config-framework
dependency, reads no environment, and performs no import-time side effects.

## 15. Endurance and capacity stability

Bounded local endurance measurement (OCME 030; repeated sequential load,
concurrent waves at capacity, repeated saturation/recovery cycles, repeated
client-abort cycles, and all failure paths cycled) classified, from the
installed runtime:

- The opt-in execution gate stays **exact and reusable** under repeated
  load: measured `max_active` never exceeds the configured capacity, and a
  behavioral full-capacity wave succeeds after every endurance phase — no
  gradual capacity loss.
- Repeated saturation and recovery **never convert operational overload
  into epistemic failure**: the rejection shape stays the bounded
  `erie_mcp_execution_capacity` tool error, with zero adapter calls for
  rejected work, every cycle.
- **Client-abandoned synchronous work retains capacity until actual
  completion**, including across repeated abort cycles; capacity returns
  only when the work's own bound finishes.
- Operational **request correlation, authentication state, and admission
  state do not accumulate** into semantic execution: a final sentinel
  request carries only its own correlation id, post-load missing/invalid
  credentials are still rejected with zero adapter calls, and deterministic
  identities are identical before load, after each load phase, and across
  clean and abrupt restarts.
- **Thread behavior** (measured via stdlib `threading` inspection): the
  count rises at startup/warm-up, then holds stable while load continues —
  ANYIO-OWNED WARM POOL, not ERIE-owned growth — and returns to the
  pre-server baseline after shutdown. ERIE creates no per-request threads.
- **Memory behavior** (coarse OS-native working-set observation via
  stdlib `ctypes`): warm-up rise, then a stable plateau through continued
  load — WARM-UP THEN PLATEAU. These are coarse quiescent-point
  observations, **not** heap-leak detection and **not** a production
  capacity guarantee; no throughput or capacity-planning recommendation is
  made (that belongs to a separate benchmark milestone, if ever).

Measurement limitation: bounded local endurance on one machine; the SDK
does not expose a supported active-session counter, so session stability
is proven behaviorally (new sessions keep initializing; closed sessions
go away; the service stays responsive), not by internal counters.

## 16. Clean-install operator proof

The proof executed for this contract (OCME 027): built the wheel from the
locked source, installed it into a fresh venv with the MCP extra, and drove
the documented launch from **two consumer cwds unrelated to the repository**
with `PYTHONPATH` unset — health probes, an authenticated-ownership
check (no credential anywhere), a real `erie.ask` execution with identity
parity `rans_259aabc9b7264638`, and graceful shutdown — all without touching
the source tree. See the OCME 027 report for the recorded transcript.
