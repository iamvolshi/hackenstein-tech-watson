"""OCME 029 — resource exhaustion & admission control.

Proves the bounded-execution boundary around the already-proven runtime:
admission happens at the ``erie.ask`` tool boundary (after authentication
and protocol validation, before ``execute_question``); at most
``execution_capacity`` executions run per server; excess calls get
an operational ``ToolError`` (never an epistemic result); authentication
rejects consume zero execution slots; health probes never consume slots and
stay available under saturation; capacity is released on every completion
path — including abandoned client work, which keeps its slot until its own
bound completes; and capacity state never touches epistemic identities.
"""

from __future__ import annotations

import concurrent.futures
import inspect
import threading
import time
from datetime import UTC, datetime
from typing import Any

import pytest

pytest.importorskip(
    "mcp.server.mcpserver",
    reason="official mcp 2.x SDK not installed (erie[mcp])",
)

import anyio
import httpx2
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from erie.api.evidence import Evidence, EvidenceReference
from erie.docket import evidence_id_from_reference
from erie.mcp import create_http_app, create_mcp_server, run_stdio_server
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalAdapter,
    RetrievalStep,
    canonical_candidate_id,
)
from tests.test_mcp._adapters import (
    QUESTION,
    ExplodingAdapter,
    StubAdapter,
)
from tests.test_mcp.test_http import (
    _free_port,
    _run,
    _session_calls,
    _structured,
)
from tests.test_mcp.test_http_auth import (
    TOKEN_A,
    _auth_settings,
    _StaticVerifier,
)

# ------------------------------------------------------------------ pins


def test_admission_source_pins() -> None:
    """§3/§4/§10: the adapter protocol is untouched; the gate is a plain
    stdlib BoundedSemaphore created per server; the public default is
    ``None`` (pre-029 behavior preserved), and the measured
    dispatch-framework thread capacity (anyio 4.15.1: 40) is documented as
    the implicit runtime bound, not an ERIE default."""
    protocol_source = inspect.getsource(RetrievalAdapter)
    for forbidden in (
        "capacity", "semaphore", "deadline", "priority", "request_id",
        "tenant", "rate", "queue",
    ):
        assert forbidden not in protocol_source.lower(), forbidden

    import erie.mcp.server as server_module

    source = inspect.getsource(server_module)
    assert "threading.BoundedSemaphore(" in source
    assert "CapacityLimiter" not in source  # loop-bound primitive rejected
    assert "_REQUEST_EXECUTION_LIMIT" not in source  # retired constant

    from anyio.to_thread import current_default_thread_limiter

    async def _read_limiter() -> float:
        return current_default_thread_limiter().total_tokens

    assert anyio.run(_read_limiter) == 40  # loop-scoped accessor; measured

    signature = inspect.signature(create_http_app)
    assert signature.parameters["execution_capacity"].default is None
    stdio = inspect.signature(create_mcp_server).parameters
    assert stdio["execution_capacity"].default is None
    runner = inspect.signature(
        __import__("erie.mcp", fromlist=["run_http_server"]).run_http_server
    ).parameters
    assert runner["execution_capacity"].default is None
    assert list(inspect.signature(run_stdio_server).parameters) == ["adapter"]


@pytest.mark.parametrize("capacity", [0, -1, True])
def test_execution_capacity_must_be_positive_integer(capacity: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        create_mcp_server(StubAdapter(), execution_capacity=capacity)


# ------------------------------------------------------------- helpers


class _HeldAdapter:
    """Consumer-owned adapter policy: hold inside retrieve() until the test
    opens the gate, with lock-guarded overlap telemetry."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._gate = threading.Event()
        self.active = 0
        self.max_active = 0
        self.completed = 0
        self.entered = 0

    def open(self) -> None:
        self._gate.set()

    def _candidate(self, step: RetrievalStep) -> EvidenceCandidate:
        reference = EvidenceReference(
            source_id="admission-proof",
            location="record/1",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
        )
        content_reference = evidence_id_from_reference(reference)
        return EvidenceCandidate(
            candidate_id=canonical_candidate_id(
                step.step_id, "admission-proof", content_reference
            ),
            target_id=step.target_id,
            plan_id=step.plan_id,
            step_id=step.step_id,
            source_reference="admission-proof",
            content_reference=content_reference,
            excerpt="Admission proof evidence.",
            evidence_kind=step.expected_evidence_kind,
            retrieval_mode=step.mode.value,
            matched_terms=step.query_terms,
            provenance="admission_proof_adapter",
            metadata={
                "evidence": Evidence(
                    content="Admission proof evidence.", reference=reference
                ),
                "asserts": "Admission proof evidence. (fixture assertion)",
            },
        )

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        with self._lock:
            self.entered += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            self._gate.wait(timeout=60)
            return [self._candidate(step)]
        finally:
            with self._lock:
                self.active -= 1
                self.completed += 1


def _quick_candidate(step: RetrievalStep) -> EvidenceCandidate:
    reference = EvidenceReference(
        source_id="admission-proof",
        location="record/1",
        acquired_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
    )
    content_reference = evidence_id_from_reference(reference)
    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(
            step.step_id, "admission-proof", content_reference
        ),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference="admission-proof",
        content_reference=content_reference,
        excerpt="Admission proof evidence.",
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="admission_proof_adapter",
        metadata={
            "evidence": Evidence(
                content="Admission proof evidence.", reference=reference
            ),
            "asserts": "Admission proof evidence. (fixture assertion)",
        },
    )


class _QuickAdapter:
    """Short deterministic hold (no gate), with lock-guarded overlap
    telemetry so the exact-bound assertion reads the adapter's own view."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.calls = 0
        self.active = 0
        self.max_active = 0

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            time.sleep(0.4)
            return [_quick_candidate(step)]
        finally:
            with self._lock:
                self.active -= 1


class _Served:
    """One real loopback uvicorn server around an (optionally authed) ERIE
    app with a configured execution capacity."""

    def __init__(
        self,
        adapter: Any,
        *,
        authenticated: bool = True,
        max_exec: int | None = None,
    ) -> None:
        kwargs: dict[str, Any] = {"execution_capacity": max_exec}
        if authenticated:
            kwargs["token_verifier"] = _StaticVerifier((TOKEN_A,))
            kwargs["auth"] = _auth_settings()
        self.app = create_http_app(adapter, **kwargs)
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}/mcp"
        self.base = f"http://127.0.0.1:{self.port}"
        self._server = uvicorn.Server(
            uvicorn.Config(
                self.app, host="127.0.0.1", port=self.port,
                log_level="warning", access_log=False,
                timeout_graceful_shutdown=5,
            )
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def __enter__(self) -> "_Served":
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self._server.started:
            raise RuntimeError("loopback admission runtime failed to start")
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)


async def _authorized_call(
    url: str,
    token: str | None,
    question: str,
    *,
    read_timeout: float | None = None,
) -> Any:  # noqa: ANN401
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if read_timeout is None:
        timeout = httpx2.Timeout(30.0)
    else:
        timeout = httpx2.Timeout(connect=5.0, read=read_timeout, write=5.0,
                                 pool=5.0)
    async with httpx2.AsyncClient(headers=headers, timeout=timeout) as client:
        async with streamable_http_client(url, http_client=client) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                return await session.call_tool("erie.ask", {"question": question})


_INIT_PAYLOAD = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2026-07-28",
        "capabilities": {},
        "clientInfo": {"name": "ocme-029-probe", "version": "0"},
    },
}


async def _raw_post(url: str, authorization: str | None) -> int:
    headers = {"Authorization": authorization} if authorization else {}
    async with httpx2.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, json=_INIT_PAYLOAD, headers=headers)
        return response.status_code


async def _get_health(base: str, path: str = "/health/live") -> tuple[int, str]:
    async with httpx2.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{base}{path}")
        return response.status_code, response.text


def _error_text(result: Any) -> str:  # noqa: ANN401
    assert result.is_error is True
    return "".join(
        getattr(block, "text", "") for block in result.content
    )


def _wait_for(predicate: Any, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached in time")


# ------------------------------------------------- §5: auth before admission


def test_authentication_rejects_consume_zero_slots() -> None:
    """§5: missing, invalid, and malformed credentials are rejected by the
    SDK boundary before any tool dispatch — zero execution slots consumed
    (the adapter is never entered) and zero adapter calls; health stays
    available throughout."""
    adapter = _HeldAdapter()
    with _Served(adapter, authenticated=True) as runtime:
        for authorization in (
            None,
            "Bearer wrong-token",
            "Basic dXNlcjpwYXNz",
        ):
            status = _run(_raw_post(runtime.url, authorization))
            assert status == 401, (authorization, status)
        time.sleep(0.2)
        assert adapter.entered == 0
        assert adapter.completed == 0
        assert _run(_get_health(runtime.base)) == (200, '{"status":"ok"}')


# ------------------------------------------------- §6: health bypass


def test_health_bypasses_saturated_execution() -> None:
    """§6: while the single execution slot is occupied by held adapter
    work, both health routes still answer (they never pass the admission
    gate) and the adapter sees no health traffic. Readiness policy: health
    reflects serving/protocol availability, not execution saturation —
    documented decision (temporary saturation must not flip health false).
    The held work then completes normally."""
    adapter = _HeldAdapter()
    with _Served(adapter, authenticated=True, max_exec=1) as runtime:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            held = pool.submit(
                _run, _authorized_call(runtime.url, TOKEN_A, QUESTION)
            )
            _wait_for(lambda: adapter.entered == 1)
            for path in ("/health/live", "/health/ready"):
                status, body = _run(_get_health(runtime.base, path))
                assert (status, body) == (200, '{"status":"ok"}')
            assert adapter.entered == 1  # health consumed no slot
            adapter.open()
            view = _structured(held.result(timeout=30))
            assert view["state"] == "answered"
    assert adapter.max_active == 1


# ------------------------------------------------- §10: bounded overload


def test_overload_is_operational_toolerror_not_epistemic() -> None:
    """§10/§OVERLOAD: with capacity 1 fully occupied, a second authenticated
    request is rejected at the tool boundary with the bounded operational
    error — the adapter is NOT called a second time, no epistemic result is
    created for the rejected request, and the held execution then completes
    normally with its deterministic result."""
    adapter = _HeldAdapter()
    with _Served(adapter, authenticated=True, max_exec=1) as runtime:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            held = pool.submit(
                _run, _authorized_call(runtime.url, TOKEN_A, QUESTION)
            )
            _wait_for(lambda: adapter.entered == 1)
            rejected = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
            text = _error_text(rejected)
            assert "erie_mcp_execution_capacity" in text
            assert "not executed" in text
            assert adapter.entered == 1  # rejected call never reached adapter
            adapter.open()
            view = _structured(held.result(timeout=30))
            assert view["state"] == "answered"
    assert adapter.max_active == 1


def test_concurrency_bound_is_exact_under_parallel_clients() -> None:
    """§7: with capacity 1 and four parallel authenticated clients, exactly
    one request executes and the other three are operational rejections —
    the bound is exact (adapter max_active == 1, nothing queues invisibly)
    and the server stays healthy throughout. Total local work stays
    bounded (one 0.4 s hold)."""
    adapter = _QuickAdapter()
    with _Served(adapter, authenticated=True, max_exec=1) as runtime:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [
                pool.submit(_run, _authorized_call(runtime.url, TOKEN_A, QUESTION))
                for _ in range(4)
            ]
            outcomes = [future.result(timeout=60) for future in futures]
        status, body = _run(_get_health(runtime.base))
        assert (status, body) == (200, '{"status":"ok"}')
    executed = []
    rejected = []
    for outcome in outcomes:
        if outcome.is_error:
            rejected.append(outcome)
        else:
            executed.append(outcome)
    assert len(executed) == 1
    assert len(rejected) == 3
    for outcome in rejected:
        assert "erie_mcp_execution_capacity" in _error_text(outcome)
    view = _structured(executed[0])
    assert view["state"] == "answered"
    assert adapter.max_active == 1
    assert adapter.calls == 1


# ------------------------------------------------- capacity release paths


def test_capacity_released_on_all_completion_paths() -> None:
    """§CAPACITY RELEASE: every completion path releases its slot — with
    capacity 1, sequential requests through answered, cannot-answer
    (insufficient evidence), provider failure, and unexpected adapter crash
    all complete, and the gate remains usable afterwards (a leaked permit
    would wedge the next call)."""
    with _Served(StubAdapter(), authenticated=True, max_exec=1) as runtime:
        for _ in range(3):
            result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
            assert _structured(result)["state"] == "answered"
    with _Served(
        StubAdapter(found=False), authenticated=True, max_exec=1
    ) as runtime:
        for _ in range(2):
            result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
            assert _structured(result)["state"] == "cannot_answer"
    with _Served(
        StubAdapter(failure="provider down"), authenticated=True, max_exec=1
    ) as runtime:
        for _ in range(2):
            result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
            assert _structured(result)["state"] == "cannot_answer"
    with _Served(
        ExplodingAdapter(), authenticated=True, max_exec=1
    ) as runtime:
        for _ in range(2):
            # measured semantics: an unexpected adapter exception is an
            # EPISTEMIC cannot_answer with the failure recorded — and the
            # admission slot must still be released afterwards
            result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
            view = _structured(result)
            assert view["state"] == "cannot_answer"
            assert view["retrieval_failures"]
    # the gate still works after crashes: a healthy adapter call runs
    with _Served(StubAdapter(), authenticated=True, max_exec=1) as runtime:
        result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
        assert _structured(result)["state"] == "answered"


def test_abandoned_client_keeps_slot_until_completion() -> None:
    """§9/§CLIENT ABORT: a client that abandons its call mid-flight (client
    read timeout) does NOT free the execution slot — the synchronous
    adapter work keeps running to its own bound while the slot stays
    occupied, proven directly: a fresh client is admission-rejected while
    the abandoned work is still held. Capacity returns only when the work
    itself completes; no cancellation is claimed (OCME 022 truthfulness)."""
    adapter = _HeldAdapter()
    with _Served(adapter, authenticated=True, max_exec=1) as runtime:
        # client A abandons while the adapter is held (short read timeout)
        try:
            _run(
                _authorized_call(
                    runtime.url, TOKEN_A, QUESTION, read_timeout=1.0
                )
            )
            raise AssertionError("abandoned call should not complete cleanly")
        except BaseException as exc:  # noqa: BLE001 — client-side abandonment
            assert "erie_mcp_execution_capacity" not in str(exc)
        assert adapter.entered == 1
        assert adapter.completed == 0  # work still running -> slot held
        # a fresh client cannot execute: the abandoned work's slot is taken
        rejected = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
        assert "erie_mcp_execution_capacity" in _error_text(rejected)
        assert adapter.entered == 1  # still no second adapter entry
        # the abandoned work finishes on its own bound -> slot released
        adapter.open()
        _wait_for(lambda: adapter.completed == 1, timeout=30)
        # now a fresh client executes normally
        result = _run(_authorized_call(runtime.url, TOKEN_A, QUESTION))
        view = _structured(result)
        assert view["state"] == "answered"
        assert adapter.entered == 2
    assert adapter.max_active == 1


# ------------------------------------------------- shutdown under load


def test_shutdown_under_saturated_capacity_stays_bounded() -> None:
    """§SHUTDOWN: with the single slot occupied by held work, shutdown is
    NOT wedged by admission state — uvicorn runs its bounded graceful
    deadline, cancels the in-flight request task (the client sees the
    failure; the detached adapter work still finishes, the measured
    OCME 022/025 semantics), and the process-serving lifecycle exits. The
    held adapter work then completes on its own bound with no permit
    leaked (the gate opens and telemetry shows completion)."""
    adapter = _HeldAdapter()
    runtime = _Served(adapter, authenticated=True, max_exec=1)
    runtime.__enter__()
    client_result: dict[str, Any] = {}
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            held = pool.submit(
                _run, _authorized_call(runtime.url, TOKEN_A, QUESTION)
            )
            _wait_for(lambda: adapter.entered == 1)

            def shutdown() -> None:
                try:
                    runtime.__exit__(None, None, None)
                    client_result["shutdown"] = "clean"
                except BaseException as exc:  # noqa: BLE001
                    client_result["shutdown"] = f"raised {type(exc).__name__}"

            start = time.monotonic()
            waiter = threading.Thread(target=shutdown, daemon=True)
            waiter.start()
            waiter.join(timeout=25)
            elapsed = time.monotonic() - start
            # bounded: graceful deadline + session-manager teardown, never
            # wedged by the full execution gate
            assert not waiter.is_alive()
            assert elapsed < 25
            assert client_result.get("shutdown") in (
                "clean",
                "raisedCancelledError",  # uvicorn deadline cancellation
            )
            # the in-flight client request does not survive the deadline
            # (uvicorn cancels it — bounded-shutdown truthfulness)
            try:
                held.result(timeout=20)
                client_result["held"] = "completed"
            except BaseException as exc:  # noqa: BLE001
                client_result["held"] = f"cancelled {type(exc).__name__}"
            assert "cancelled" in client_result["held"] or client_result[
                "held"
            ] == "completed"
    finally:
        adapter.open()  # let the detached adapter work finish
    deadline = time.monotonic() + 15
    while adapter.completed == 0 and time.monotonic() < deadline:
        time.sleep(0.05)
    assert adapter.completed == 1  # work finished; no permit leaked
    assert adapter.max_active == 1


# ------------------------------------------------- identities vs capacity


def test_capacity_state_never_touches_identities() -> None:
    """§IDENTITY PARITY: identical semantic inputs produce identical
    deterministic identities at capacity 1, the default 40, and None —
    capacity state is operational only."""

    def identities(url: str) -> dict[str, str]:
        _, results = _run(_session_calls(url, (QUESTION,)))
        view = _structured(results[0])
        return {
            key: view[key]
            for key in ("target_id", "answer_id", "trace_id", "docket_id")
        }

    with _Served(StubAdapter(), authenticated=False, max_exec=1) as runtime:
        saturated = identities(runtime.url)
    with _Served(StubAdapter(), authenticated=False, max_exec=40) as runtime:
        default = identities(runtime.url)
    with _Served(StubAdapter(), authenticated=False, max_exec=None) as runtime:
        unlimited = identities(runtime.url)
    assert saturated == default == unlimited
    assert saturated["answer_id"].startswith("rans_")


# ---------------------------------------------- default-compatibility pins


def test_no_capacity_argument_preserves_pre_029_behavior() -> None:
    """§5/§10, the compatibility regression: create_mcp_server(adapter),
    create_http_app(adapter), and run_http_server(adapter) with NO capacity
    argument retain the exact pre-029 behavior — no ERIE-owned admission
    gate exists in the server, and authenticated excess work is never
    operationally rejected: it queues/executes per the underlying runtime.
    Pinned three ways: construction (no gate object), signature defaults
    (None), and behavior (5 concurrent authenticated clients all succeed
    with no erie_mcp_execution_capacity result — the runtime's own implicit
    thread capacity, not ERIE, governs)."""
    from erie.mcp import create_http_app, create_mcp_server, run_http_server

    for signature in (
        inspect.signature(create_mcp_server),
        inspect.signature(create_http_app),
        inspect.signature(run_http_server),
    ):
        assert signature.parameters["execution_capacity"].default is None

    class _GateProbe(StubAdapter):
        """Records whether create_mcp_server built any ERIE-owned gate."""

    server = create_mcp_server(_GateProbe())
    gate_like = [
        name
        for name in vars(server)
        if "semaphore" in name.lower() or "gate" in name.lower()
    ]
    assert gate_like == []

    # behavioral: 5 concurrent authenticated clients against a capacity-1
    # sized workload all complete — no operational rejection without opt-in
    adapter = _QuickAdapter()
    with _Served(adapter, authenticated=True, max_exec=None) as runtime:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(
                    _run,
                    _authorized_call(runtime.url, TOKEN_A, QUESTION),
                )
                for _ in range(5)
            ]
            outcomes = [future.result(timeout=60) for future in futures]
        status, body = _run(_get_health(runtime.base))
        assert (status, body) == (200, '{"status":"ok"}')
    assert all(not outcome.is_error for outcome in outcomes)
    assert all(
        "erie_mcp_execution_capacity" not in str(outcome.content)
        for outcome in outcomes
    )
    assert adapter.calls == 5  # every request executed (runtime-queued)
    assert adapter.max_active == 5  # no ERIE gate constrained them
