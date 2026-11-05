# ERIE

**Epistemic Retrieval & Intelligence Engine**

AI can only be as trustworthy as the information it can ground, trace, and explain.

ERIE transforms disconnected data into structured investigation state: targets, criteria, retrieval plans, evidence candidates, bindings, sufficiency judgments, understanding reports, portable retrieval seeds, and answer-readiness packets.

The goal is not to retrieve similar text.

The goal is to determine what the available evidence supports, what remains unresolved, what conflicts, what is stale, what discriminator is missing, and whether an answer is allowed at all.

## The problem

Important information is usually scattered everywhere.

It lives in files, messages, databases, logs, timelines, reports, and systems that do not naturally agree with one another.

Finding a piece of data is not the same thing as understanding what that data means, where it came from, how it connects to other information, or whether it actually supports a conclusion.

Most retrieval systems stop too early. They find chunks and hand them to a model.

ERIE is built for the gap after retrieval and before generation.

## What ERIE is for

ERIE helps applications turn raw, disconnected information into evidence-grounded investigation state.

It is built to preserve things that often get lost in normal AI retrieval:

- where information came from
- why information was retrieved
- what criterion caused the retrieval
- which evidence candidate maps to which criterion
- whether evidence is sufficient, insufficient, contradictory, stale, ambiguous, or missing a discriminator
- what is ready for answering
- what blocks answering
- the trace path through every meaningful transformation

The goal is not just to find relevant text.

The goal is to preserve enough structure to audit how the system got from a target to an answer-ready or cannot-answer state.

## Evidence-first answer pipeline

ERIE follows a strict order:

> **Evidence first. Reasoning second. Generation last.**

The current target-directed retrieval and answer-readiness stack is:

```text
Target
  ↓
Satisfaction Criteria
  ↓
Retrieval Plan
  ↓
Retrieval Run
  ↓
Evidence Candidates
  ↓
Evidence Bindings
  ↓
Sufficiency Evaluation
  ↓
Understanding Report
  ↓
Retrieval Understanding Seed
  ↓
Answer Readiness Packet
```

This pipeline is intentionally conservative.

ERIE does not generate a final answer merely because it retrieved evidence. It first determines whether the evidence state permits an answer.

## Target-directed retrieval

ERIE retrieval starts from a target and its unsatisfied criteria.

A retrieval plan records what evidence is needed and why.

A retrieval run records what was found.

Evidence bindings connect returned candidates back to the criteria that caused the search.

This gives ERIE a different shape from ordinary RAG:

> **RAG retrieves related text. ERIE retrieves evidence required to resolve a target.**

## Evidence sufficiency

Retrieved evidence is not automatically useful.

ERIE evaluates bound evidence against the target criteria and records criterion-level sufficiency states:

- sufficient
- insufficient
- contradictory
- stale
- ambiguous
- missing discriminator

This prevents partial, stale, conflicting, or ambiguous evidence from being silently promoted into an answer.

## Understanding reports

A retrieval understanding report assembles the target, plan, run, evidence bindings, and sufficiency evaluation into one inspectable investigation report.

It can show:

- what ERIE was trying to determine
- what evidence was needed
- what evidence was found
- which criteria were satisfied
- which criteria remain unresolved
- which evidence contradicts
- which evidence is stale
- what is ambiguous
- what discriminator is missing
- what should happen next

The report is still not a final answer.

It is investigation state.

## Retrieval understanding seeds

ERIE can project a retrieval understanding report into compact seed material.

The retrieval seed preserves traceable investigation state without copying raw content into the seed.

This keeps the seed as a portable cognitive substrate object rather than a hidden chunk cache.

The seed carries:

- target objective
- target id
- understanding report id
- plan id
- run id
- sufficiency report id
- next action
- satisfied criteria
- unresolved criteria
- contradictions
- stale evidence
- ambiguities
- missing discriminators
- evidence candidate summaries
- trace references

## Answer-readiness packets

ERIE can convert retrieval seed material into an answer-readiness packet.

The packet is the gate between investigation and any future answer renderer.

It records whether an answer layer may proceed and why.

Readiness states include:

- ready
- not ready
- blocked by contradiction
- blocked by stale evidence
- blocked by ambiguity
- blocked by missing discriminator
- blocked by insufficient evidence
- no action

The packet may contain supported answer ingredients, but it does not generate the final response.

## Chain of custody

ERIE does not stop at citations.

A source can become evidence. Evidence can become a candidate in a retrieval run. A candidate can bind to a criterion. A sufficiency report can judge whether that criterion is supported. An understanding report can describe the investigation state. A retrieval seed can carry that state forward. An answer-readiness packet can determine whether generation is allowed.

Conceptually:

```text
source
  ↓
evidence object
  ↓
retrieval candidate
  ↓
criterion binding
  ↓
sufficiency judgment
  ↓
understanding report
  ↓
retrieval seed
  ↓
answer-readiness packet
  ↓
future supported answer draft / rendered answer
```

If an output is wrong, the system should be able to walk backward through that path and show where the information entered, how it was grouped, what it was used to support, and what transformed it.

## TEMPUS and CHRONOS

ERIE separates time mechanics from chronological understanding.

### TEMPUS

**TEMPUS makes time computable.**

TEMPUS owns deterministic time mechanics such as timestamp normalization, ordering, before/after, intervals, elapsed time, gaps, overlap, duration, sequence boundaries, and temporal uncertainty.

TEMPUS can establish that Project Alpha disappeared for 93 days, 21 hours, and 17 minutes.

TEMPUS does not decide why.

### CHRONOS

**CHRONOS makes chronology understandable.**

CHRONOS uses TEMPUS to organize what appeared and changed through time: people, projects, places, systems, events, actions, recurrence, frequency, duration, and gaps.

Chronological views can stack:

```text
moment → day → week → month → calendar quarter → year
```

An organization may also provide its own fiscal calendar. ERIE does not invent one.

CHRONOS records the temporal pattern. It does not decide what that pattern means.

## ERIE is an engine, not an application

ERIE does not try to be a legal product, medical product, finance product, investigation product, or security product.

Those domains belong in applications.

ERIE provides the underlying evidence, retrieval, provenance, temporal, target, sufficiency, understanding, seed, and answer-readiness layer those applications can use.

SHERLOCK is one application that consumes ERIE.

## What makes it different

ERIE is designed around evidence, lineage, chronology, relationships, contradiction, unresolved criteria, and reusable investigation state rather than treating retrieval as a bag of similar text chunks.

It is also designed to stay independent of any one model provider, database, or application.

That means providers can change without forcing the whole engine to change with them.

## Current status

ERIE v1.0.2 remains the platform-complete baseline.

The current post-platform construction phase has completed the target-directed retrieval and answer-readiness stack through **ERIE-010**:

```text
ERIE-005  Target-Directed Retrieval Planning
ERIE-006  Retrieval Execution & Evidence Binding
ERIE-007  Evidence Sufficiency Evaluation
ERIE-008  Retrieval Understanding Report
ERIE-009  Piggyback Seed Integration for Retrieval Understanding
ERIE-010  Evidence-Grounded Answer Readiness Packet
```

Latest reported verification after ERIE-010:

- `ruff`: clean across `src/erie/target` and `tests/test_target`
- `mypy --strict`: clean across all 16 source files in `src/erie/target`
- `pytest`: 5,201 tests passing
- `tests/test_target/`: 240 tests

The next planned milestone is ERIE-011: supported answer draft construction.

See [ARCHITECTURE-LOCK.md](ARCHITECTURE-LOCK.md) and [ROADMAP.md](ROADMAP.md).

## MCP runtime: stdio and Streamable HTTP

ERIE supports MCP (Model Context Protocol) over stdio and over Streamable HTTP,
built on the official MCP SDK:

```sh
pip install "erie[mcp]"
```

```python
# stdio: serves erie.ask until stdin closes (how MCP hosts launch ERIE)
from erie.mcp import run_stdio_server

run_stdio_server(my_retrieval_adapter)

# Streamable HTTP: process runner, loopback by default
from erie.mcp import run_http_server

run_http_server(my_retrieval_adapter)  # http://127.0.0.1:8000/mcp

# Streamable HTTP: ASGI application construction (binds nothing)
from erie.mcp import create_http_app

app = create_http_app(my_retrieval_adapter)  # serve with any ASGI server
```

Both transports reuse the identical server: the same `erie.ask` tool, schema,
projection, identity handling, and failure handling. `run_http_server` binds
`127.0.0.1` by default — external binding is a deliberate consumer decision.
The base `erie` install does not require the MCP SDK; it is bounded to the
`erie[mcp]` extra (the SDK bundles its own HTTP serving stack).

The `erie.ask` tool executes the full evidence-grounded question path and returns the
epistemic result as structured MCP output: state (answered | cannot_answer), the rendered
text, deterministic answer/trace/docket identities, the evidence behind the answer,
per-criterion support, unresolved gaps, and provider retrieval failures. The epistemic
result is identical over direct execution, stdio, and HTTP.

Proven lifecycle: one server process serves repeated sequential requests with no state
leakage between them — each `erie.ask` call is isolated, deterministic identities are
reproduced exactly, and closing the client shuts the stdio server down cleanly. Over
HTTP, the transport has been proven on loopback: multiple sequential MCP client
sessions can use one server process, a disconnecting client does not stop the server,
and explicit shutdown terminates it cleanly.

Proven with simultaneous clients: a single ERIE Streamable HTTP server can serve
multiple simultaneous independent MCP client sessions (measured up to five at once)
while keeping executions isolated — evidence, gaps, failures, and deterministic
identities stay correctly associated with their originating request, and one client's
disconnect or abort does not affect its active peers. Protocol-invalid input is
contained in the offending request; the server and other clients continue normally.

Proven under concurrency: multiple outstanding `erie.ask` calls from one client execute
concurrently over both stdio and Streamable HTTP (adapter max-active above 1 measured
on both transports), and every response, evidence set, failure, and deterministic
identity stays correctly associated with its own request. The injected consumer
adapter may also be invoked concurrently across independent client sessions — an
adapter that needs serialization must provide it itself; ERIE does not serialize
adapter calls.

Proven under client abort: MCP client disconnect does not guarantee cancellation of an
in-flight `RetrievalAdapter` call. Synchronous tool handlers run on worker threads, and
no cancellation signal reaches ERIE or the adapter when a client disappears — abandoned
work runs to its own completion (or the adapter's own bound) and the eventual result is
discarded, with no fabricated epistemic failure and no automatic persistence.
RetrievalAdapter implementations are responsible for bounding external work they
initiate, including network requests, subprocesses, and other blocking operations.
Explicit server shutdown waits for in-flight adapter work bounded this way; it
cannot force-cancel a running consumer adapter.

Proven authenticated HTTP boundary (opt-in): ERIE's Streamable HTTP MCP runtime can be
constructed with an authentication boundary — pass an official-SDK `TokenVerifier` and
`AuthSettings` to `create_http_app`, `create_mcp_server`, or `run_http_server` — and
that boundary rejects unauthenticated and invalid bearer credentials with HTTP 401
before `erie.ask` can execute (no adapter call, no ERIE execution; authentication
rejection is never converted into a `cannot_answer` or retrieval failure). The
credential policy is entirely consumer-supplied: ERIE adds no verifier, stores no
identity, and has no default credential. Authentication is transport/security state
only: it does not alter evidence, reasoning, answer semantics, or any deterministic
ERIE identity, and credential values never appear in result surfaces.

Proven supervised-service boundary: the Streamable HTTP runtime runs as a foreground
process under an external supervisor. `create_http_app` registers two minimal health
routes (`/health/live`, `/health/ready` by default; configurable or omittable) whose
responses are a constant `{"status": "ok"}` — they invoke no ERIE execution, make no
adapter call, create no MCP session, and reveal no internal state; liveness means the
serving process is up, readiness means the app lifespan (the SDK's session manager)
has completed, and neither says anything about providers, evidence, or future answers.
When an MCP path collides with a health path, construction fails loudly instead of
shadowing. `run_http_server` bounds graceful shutdown explicitly
(`graceful_shutdown_timeout`, default 5 seconds — the installed SDK's own
streamable-http runner exposes no such cap): bounded in-flight work drains within the
window; work still running at the deadline is never force-cancelled by anyone, the
listener closes, and terminating the process then is the supervisor's decision. Once
shutdown begins, new requests are not expected to be served. A restarted fresh process
rebinds and reproduces identical deterministic identities for identical inputs; MCP
sessions and any authentication sessions are not persistent across process restarts
(the consumer's auth policy is reloaded by the new process), and in-flight requests
are not recovered after process death — explicit persistence (`FileExecutionRepository`)
remains loadable by identity across restarts.

Proven operational-observability boundary: every HTTP request through the composed
service carries an operational correlation id — generated when `x-request-id` is
absent, preserved only when a caller-supplied value is already bounded and
injection-safe (1–128 characters of letters, digits, `.`/`_`/`-`; anything else is
replaced, never echoed) — returned on the response and correlated into a small
structured event vocabulary on the standard-library `erie.mcp` logger
(`http.request_started`, `http.request_completed`, and the tool-level
`mcp.request_completed` carrying the epistemic outcome classified at its owning
layer, `ERIE_EXECUTION`). Health probes log at DEBUG so probe traffic cannot flood an
INFO-configured stream. Events are operator telemetry only: bounded fields (event,
request id, route, status, duration from a monotonic clock, tool, outcome, outcome
layer) and never question text, answer text, evidence content, credentials, or
credential headers; single-line JSON encoding plus id validation make log-line and
header injection impossible. Correlation propagation into the SDK's worker-thread
tool dispatch was measured, not assumed: the tool event carries the request id when
the dispatch framework provides it and simply omits it when it does not — never a
fabricated id. Operational request ids do not affect any deterministic ERIE identity.
Logging ownership stays layered: ERIE emits through one library logger and never
configures handlers, formats, root-logger behavior, or import-time logging — the
consumer (or service runner) owns destinations and severities. The metrics boundary
is a documented deferral: no `/metrics` endpoint, no counters registry, no new
dependency — the audit found no usable native metrics surface (the SDK's
`opentelemetry-api` dependency is API-only, with no recorder to emit through; uvicorn
ships no metrics hooks).

Proven operator-configuration boundary: every deployment setting enters ERIE
as an explicit function argument — audited and pinned (OCME 027). ERIE reads
no environment variables, loads no `.env` or config files, and performs no
import-time configuration; `run_stdio_server(adapter)` is stdio's entire
configuration surface. Invalid configuration fails closed: an unpaired
`token_verifier` or a health/MCP path collision raises at construction, a
malformed MCP path is rejected (never silently normalized), and an
unresolvable host or occupied port exits nonzero with no listener left
behind. `port=0` binds an OS-chosen port that uvicorn — the socket owner —
publishes on its own lifecycle stream; ERIE adds no second reporting
channel. The service is configuration-deterministic: identical deterministic
identities across port, request-id, logging-destination, MCP-path, process,
and working-directory variation (launched with `PYTHONPATH` unset from
directories unrelated to the repository). Restart, kill-after-deadline, and
stdout/stderr capture belong to the external supervisor; TLS termination and
public exposure belong to a reverse proxy, and no `X-Forwarded-*` header
influences ERIE's authorization or behavior. The first-party operator
example is `examples/operator_service.py`; the runbook and ownership
contract are `docs/operations.md`, the settings reference
`docs/configuration.md`.

Proven endurance stability: under repeated bounded load (sequential,
concurrent at capacity, repeated saturation/recovery, repeated client
aborts, and cycled failure paths — OCME 030), the opt-in execution gate
stays exact and reusable with no gradual capacity loss; repeated saturation
and recovery never convert operational overload into epistemic failure;
abandoned client work retains capacity until actual completion; request
correlation, authentication state, and admission state do not accumulate
into semantic execution or deterministic identities; threads show a bounded
warm pool (anyio-owned) that returns to baseline at shutdown; coarse
working-set observation shows warm-up rise then a stable plateau. These are
bounded local endurance classifications, not production capacity guarantees
or throughput benchmarks.

Proven reference retrieval (OCME 031) with proposition-level support
integrity (OCME 032): a first-party reference provider
(`examples/wikipedia_provider.py`, Wikipedia's public MediaWiki API — no
credentials, no new dependency) implements the public `RetrievalAdapter`
contract end-to-end: a consumer question retrieves actual external source
material, maps it into evidence candidates carrying explicit source title,
article URL, and a bounded excerpt, and ERIE alone decides what the material
establishes. ERIE's support contract distinguishes material that
*establishes* the requested proposition from material that merely *discusses
the subject*: a candidate counts as supporting only when its provider
declares (`asserts`) a claim it stands behind from the candidate's own
excerpt; kind-matching or subject overlap never promotes. In the canonical
demonstration, two of five retrieved Moby-Dick candidates (an album and a
whale article, a film that merely states derivation) stay retrieved-but-not-
supporting while three candidates whose excerpts positively attribute
authorship carry the answer — and a provider-honesty seam, not ERIE,
remains the epistemic boundary. Live retrieval against the real API was
executed and recorded (HTTP 200, answered with full provenance); the
committed test suite runs the same provider over frozen response fixtures
with zero network access and proves direct / MCP stdio / MCP HTTP parity
for identical fixtures. A broken provider surfaces FAILED retrieval steps
(`retrieval_failures`) and never masquerades as "the source knows nothing";
retrieved text — including injected instructions — stays untrusted evidence
data, never execution authority, and can never mark candidates supporting.
Provenance inspection (answer → supporting evidence → source URL/title →
excerpt), persistence across source changes, a clean-wheel consumer proof
(`PYTHONPATH` unset, no editable install, no source-tree import), and
base-package purity (no HTTP client, no MCP leak, no Wikipedia dependency,
no import-time network) are all demonstrated in `docs/reference-provider.md`.
The provider is a reference integration, not ERIE's built-in knowledge base
and not an authority that automatically establishes truth.

Proven bounded-execution boundary: admission control sits at the `erie.ask`
tool boundary, after authentication and protocol validation and before any
execution (OCME 029), and is opt-in: a positive `execution_capacity` runs at
most that many executions per server (the default `None` preserves the
exact pre-029 behavior — no ERIE gate; excess work queues per the dispatch
framework's own semantics). When enabled, excess authenticated requests are rejected with
the bounded operational error `erie_mcp_execution_capacity` — an MCP tool
error, never an epistemic result: no adapter call, no `QuestionExecution`,
no identities for the rejected request. Authentication rejections consume
zero execution slots; health routes never consume slots and stay available
under full saturation (health reflects serving availability, not execution
occupancy — documented policy); the bound is exact and released on every
completion path; abandoned client work keeps its slot until its own bound
completes (no cancellation claim); shutdown under saturation stays bounded;
identical inputs produce identical identities at any capacity setting. Rate
limiting over time and connection-level limits (`limit_concurrency`,
session caps, backlog) remain proxy/deployment- and serving-stack-owned.

Proven exposure boundary: the exposure surface of the serving stack was
audited on the installed versions (OCME 028) — uvicorn's proxy-header
parsing is enabled by default with a loopback trusted-proxy set
(`FORWARDED_ALLOW_IPS` is a uvicorn-owned override; ERIE passes neither
value), and the MCP SDK's DNS-rebinding protection (Host allowlist, Origin
validation, JSON content-type and body-size checks) is automatically active
on every ERIE HTTP app. Measured invariants: a spoofed non-loopback `Host`
is rejected (421 with a valid bearer, 401 without — authentication is
evaluated before transport security), a hostile `Origin` is rejected 403,
spoofed `X-Forwarded-*`/`Forwarded` headers never bypass bearer
authentication and never alter execution, and deterministic identities are
byte-identical under every hostile-header variation — forwarded identity is
never authentication, and ERIE consumes no proxy metadata for any decision.
Binding beyond loopback remains mechanically permissive by measured
decision (the loopback default already prevents accidental exposure; no
guard flag exists), but every non-loopback combination without an
authenticated boundary behind trusted TLS termination is classified
unsupported/unsafe in `docs/operations.md` §7 — and bearer authentication
over plain HTTP does not make an untrusted-network deployment secure. TLS
termination remains external: ERIE exposes no TLS configuration of its own.

Not established by the current proof: public-internet serving (the HTTP transport is a
local/integration capability — unauthenticated by default for loopback integration, or
explicitly authenticated, which is still an authenticated loopback/integration
boundary, not a public deployment surface), TLS or transport confidentiality for
bearer tokens, production security hardening, tenant isolation, RBAC, OAuth
authorization-server flows, high availability, and ERIE-side request cancellation.
Protocol/session isolation is not security tenancy. Likewise not established:
distributed tracing, APM, metrics scraping, or any observability platform —the request-correlated event stream is operator logging, not a monitoring
backend. Nor is any deployment platform established: there is no
configuration framework, environment-variable convention, daemon manager,
secret store, or TLS boundary in ERIE — those responsibilities sit with the
consumer, the supervisor, and the proxy by the documented ownership
contract, and remain theirs. No exposure-guard flag exists either: binding
beyond loopback stays mechanically permissive, classified in documentation
rather than refused at runtime.

Legacy MCP contracts: the original vendor-neutral ABCs (`erie.api.mcp.MCPTransport`,
`MCPServer`, `MCPClient`, also re-exported from `erie` and `erie.mcp`) are deprecated
and retained only so existing imports keep resolving. They do not participate in the
runtime above — the official SDK provides transports and servers — and they are
eligible for removal in a future breaking release. New integrations use the `erie.mcp`
runtime functions with a consumer-supplied `RetrievalAdapter`.

## The Nerd Section

The deeper technical commitments include:

- evidence before reasoning
- generation last
- provenance across the full information path
- identity for meaningful transformations
- immutable history where auditability matters
- vendor-neutral adapters
- MCP as a first-class integration surface
- domain-agnostic engine design
- modular components with narrow responsibilities
- target criteria separate from retrieved candidates
- evidence bindings separate from sufficiency judgments
- sufficiency judgments separate from understanding reports
- understanding reports separate from retrieval seeds
- retrieval seeds separate from answer-readiness packets
- interpretation never silently promoted into evidence

The engine is meant to answer questions like:

> What exists?
>
> What does the evidence support?
>
> Where did this information come from?
>
> Why was this evidence retrieved?
>
> Which criterion does this evidence support?
>
> What changed over time?
>
> What is still unresolved?
>
> What blocks answering?
>
> Is the answer layer allowed to proceed?

## Relationship to SHERLOCK

SHERLOCK is an evidence reconstruction application.

ERIE is the reusable engine underneath that kind of work.

SHERLOCK can have investigation-specific behavior. ERIE stays generic so other applications can use the same evidence foundation.

## Relationship to WATSON

WATSON is separate from ERIE.

WATSON has its own repository, engine, interfaces, and outputs. It can be used when a user wants a deep conclusionary report over a data pool, but it is optional.

WATSON output is opinion, not evidence, and does not automatically become part of ERIE's evidentiary reconstruction.

## The ARCHETRON Ecosystem

ERIE is one part of ARCHETRON, a larger platform for making autonomous intelligence easier to observe, govern, understand, and trust.

- **ARCHE** uses semantic state to decide where attention should go next.
- **SHERLOCK** uses evidence reconstruction to answer questions from project history.
- **PEEP** observes real execution.
- **ARCHERAT** watches telemetry and operational behavior.
- **GATEHOUSE** handles authority and governance boundaries.
- **CTRL TOWER** gives people an operator view of the system.
- **ARCHESTRATOR** manages software engineering work.
- **ARCHEMADA** is the user-facing software engineering application.
- **DEVSnitcher** captures browser debugging evidence locally.

Each piece has a separate job. Together, they form **ARCHETRON**.

## License

Closed-source proprietary. All rights reserved. Commercial licensing only. See [LICENSE](LICENSE).
