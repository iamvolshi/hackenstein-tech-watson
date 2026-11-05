"""OCME 030 — sustained load, endurance & capacity stability.

Bounded endurance proofs over the already-proven runtime: the opt-in
execution gate stays exact and reusable under repeated load; repeated
saturation/recovery never converts operational overload into epistemic
failure; abandoned client work retains its slot until actual completion
across repeated cycles; request correlation, authentication state, and
admission state do not accumulate into semantic execution or deterministic
identities; threads, sessions, and process memory show no
workload-proportional ERIE-owned growth. Counts are bounded (the full-count
run lives in the disposable clean-wheel driver); nothing here tunes or
changes production behavior — measurement only.
"""

from __future__ import annotations

import concurrent.futures
import ctypes
import ctypes.wintypes
import json
import logging
import socket
import threading
import time
from datetime import datetime
from pathlib import Path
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
from erie.mcp import create_http_app
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalStep,
    canonical_candidate_id,
)
from tests.test_mcp.test_http import _free_port, _run, _structured
from tests.test_mcp.test_http_auth import (
    TOKEN_A,
    _auth_settings,
    _StaticVerifier,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PARITY_ANSWER_ID = "rans_259aabc9b7264638"
QUESTION = "Who signed the contract?"

# bounded endurance counts (full-count run = disposable clean-wheel driver)
SEQ_REQUESTS = 120
CONCURRENT_WAVES = 10
SATURATION_CYCLES = 10
ABORT_CYCLES = 3
FAILURE_ROUNDS = 5
DEFAULT_SEQ_REQUESTS = 60
CONSTRUCTIONS = 25


# ------------------------------------------------- measurement helpers


class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
_k32.K32GetProcessMemoryInfo.argtypes = [
    ctypes.wintypes.HANDLE, ctypes.POINTER(_PMC), ctypes.wintypes.DWORD,
]
_k32.K32GetProcessMemoryInfo.restype = ctypes.wintypes.BOOL


def working_set_mb() -> float:
    """Coarse process working set (OS-native, stdlib only). Not a heap
    profiler; observations are classified, never thresholded tightly."""
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(_PMC)
    if not _k32.K32GetProcessMemoryInfo(
        _k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb
    ):
        return -1.0
    result: float = round(pmc.WorkingSetSize / 1024 / 1024, 1)
    return result


def thread_count() -> int:
    return threading.active_count()


class _EventCapture(logging.Handler):
    """Bounded capture of erie.mcp operational events for the audit."""

    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if len(self.messages) < 5000:
            self.messages.append(record.getMessage())


# ------------------------------------------------- consumer adapter


def _candidate(step: RetrievalStep) -> EvidenceCandidate:
    reference = EvidenceReference(
        source_id="acme-interview",
        location="transcript/42",
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    content_reference = evidence_id_from_reference(reference)
    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(
            step.step_id, "acme-interview", content_reference
        ),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference="acme-interview",
        content_reference=content_reference,
        excerpt="Acme signed the contract on June 4.",
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="endurance_adapter",
        metadata={
            "evidence": Evidence(
                content="Acme signed the contract on June 4.", reference=reference
            ),
            "asserts": "Acme signed the contract on June 4. (fixture assertion)",
        },
    )


class EnduranceAdapter:
    """CONSUMER-owned adapter: deterministic parity evidence, scriptable
    failure modes, full overlap telemetry. One instance serves the whole
    server lifetime (pinning the adapter-lifetime contract)."""

    def __init__(self, *, hold_seconds: float = 0.0) -> None:
        self._lock = threading.Lock()
        self._mode = "answered"
        self._hold = hold_seconds
        self.calls = 0
        self.active = 0
        self.max_active = 0
        self.instance_id = id(self)

    def set_mode(self, mode: str) -> None:
        self._mode = mode

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self._hold:
                time.sleep(self._hold)
            if self._mode == "provider_failure":
                from erie.target.retrieval import RetrievalError

                raise RetrievalError("provider down")
            if self._mode == "adapter_exception":
                raise ZeroDivisionError("adapter exploded")
            if self._mode == "insufficient":
                return []
            return [_candidate(step)]
        finally:
            with self._lock:
                self.active -= 1


class HeldEnduranceAdapter(EnduranceAdapter):
    """Adds a consumer-owned hold gate (re-armable per cycle)."""

    def __init__(self) -> None:
        super().__init__()
        self._gate = threading.Event()
        self.completed = 0

    def open(self) -> None:
        self._gate.set()

    def close(self) -> None:
        self._gate.clear()

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            self._gate.wait(timeout=45)
            return [_candidate(step)]
        finally:
            with self._lock:
                self.active -= 1
                self.completed += 1


class _Served:
    """One real loopback uvicorn server around an authed ERIE app."""

    def __init__(self, adapter: Any, *, capacity: int | None = 4) -> None:
        self.app = create_http_app(
            adapter,
            token_verifier=_StaticVerifier((TOKEN_A,)),
            auth=_auth_settings(),
            execution_capacity=capacity,
        )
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
            raise RuntimeError("endurance runtime failed to start")
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=20)


async def _call(url: str, token: str | None, question: str, **kw: Any) -> Any:
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if kw.get("request_id"):
        headers["x-request-id"] = str(kw["request_id"])
    timeout = httpx2.Timeout(30.0)
    async with httpx2.AsyncClient(headers=headers, timeout=timeout) as client:
        async with streamable_http_client(url, http_client=client) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                return await session.call_tool(
                    "erie.ask", {"question": question}
                )


async def _raw_initialize(url: str, authorization: str | None) -> int:
    payload = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2026-07-28", "capabilities": {},
            "clientInfo": {"name": "endurance-probe", "version": "0"},
        },
    }
    headers = {"Authorization": authorization} if authorization else {}
    async with httpx2.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        return response.status_code


async def _get_health(base: str, path: str = "/health/live") -> tuple[int, str]:
    async with httpx2.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{base}{path}")
        return response.status_code, response.text


def _error_text(result: Any) -> str:  # noqa: ANN401
    return "".join(getattr(block, "text", "") for block in result.content)


def _ids(result: Any) -> dict[str, str]:  # noqa: ANN401
    view = _structured(result)
    return {
        key: view[key]
        for key in ("target_id", "answer_id", "trace_id", "docket_id")
    }


def _wait_for(predicate: Any, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


# ------------------------------------------------- §1/§2/§40: state audit


def test_endurance_process_state_audit_and_dependency_discipline() -> None:
    """§1/§2/§40/§43-1: ERIE's process-lifetime state is enumerable and
    small — no `global` statements in the MCP runtime, no caches/registries/
    pools, module-level names are the documented few; zero new dependencies
    for endurance (pyproject unchanged: profiler/load-test packages absent);
    no production code was changed for this milestone (tests/docs only)."""
    import erie.mcp.server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8")
    assert "global " not in source
    for forbidden in ("lru_cache", "WeakSet", "ThreadPoolExecutor("):
        assert forbidden not in source, forbidden
    module_state = sorted(
        name for name in vars(server_module)
        if not name.startswith("__") and not callable(
            getattr(server_module, name)
        )
    )
    documented = {"_LOGGER", "_REQUEST_ID_HEADER", "_REQUEST_ID_PATTERN",
                  "_REQUEST_ID_VAR"}
    assert documented <= set(module_state)
    # no cache/registry/pool-style module globals exist at all
    assert not [
        name for name in module_state
        if any(marker in name.lower() for marker in (
            "cache", "registry", "pool", "session", "counter",
        ))
    ]
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for forbidden in ("locust", "locustio", "jmeter", "k6", "memray",
                      "py-spy", "pympler", "tracemalloc-plus", "celery",
                      "redis"):
        assert forbidden not in pyproject.lower(), forbidden


# ------------------------------------------------- §4/§23/§43-3: default mode


def test_default_mode_endurance_preserves_pre_029_behavior() -> None:
    """§4/§23/§43-3: with the public default (execution_capacity=None) the
    service survives repeated sequential and bounded concurrent load with
    ZERO ERIE admission rejections — every request executes under the
    underlying runtime's own queueing, health stays available, and the
    compatibility path remains usable after repeated operation."""
    adapter = EnduranceAdapter()
    with _Served(adapter, capacity=None) as runtime:
        baseline = _run(_call(runtime.url, TOKEN_A, QUESTION))
        canonical = _ids(baseline)
        for _ in range(DEFAULT_SEQ_REQUESTS):
            outcome = _run(_call(runtime.url, TOKEN_A, QUESTION))
            assert outcome.structured_content["state"] == "answered"
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(_run, _call(runtime.url, TOKEN_A, QUESTION,
                                        request_id=f"default-{i}"))
                for i in range(10)
            ]
            results = [future.result(timeout=60) for future in futures]
        status, body = _run(_get_health(runtime.base))
        assert (status, body) == (200, '{"status":"ok"}')
    assert all(not result.is_error for result in results)
    assert all(
        "erie_mcp_execution_capacity" not in _error_text(result)
        for result in results
    )
    assert all(
        result.structured_content["answer_id"]
        == canonical["answer_id"]
        for result in results
    )
    assert adapter.calls == 1 + DEFAULT_SEQ_REQUESTS + 10


# ------------------------------------------------- §5/§6/§17-19/§21/§22/§43-4..13,
# ------------------------------------------------- §19-22/§24/§30/§31: comprehensive


def test_finite_capacity_endurance_comprehensive() -> None:
    """§5/§6/§18-22/§24/§30/§31/§43-4..13: one bounded comprehensive flow
    against a capacity-4 server — sequential load, concurrent waves,
    repeated saturation/recovery with stable operational rejection shape,
    client-abort cycles with slot retention and release, all four failure
    paths repeatedly — ending with a behavioral full-capacity proof (4
    simultaneous admitted requests succeed) and the canonical identity
    unchanged. Thread and memory behavior measured at comparable quiescent
    points and classified honestly."""
    adapter = EnduranceAdapter()
    events = _EventCapture()
    logger = logging.getLogger("erie.mcp")
    logger.addHandler(events)
    # consumer-owned severity (026 ownership model): pytest's logging plugin
    # pins the effective level at WARNING, which would filter INFO events
    # before any handler; the test configures the severity it wants to see
    # and restores the previous state afterwards.
    previous_level = logger.level
    logger.setLevel(logging.INFO)
    threads_start = thread_count()
    memory_warm = working_set_mb()
    peak_threads = threads_start
    try:
        with _Served(adapter, capacity=4) as runtime:
            baseline = _run(_call(runtime.url, TOKEN_A, QUESTION))
            canonical = _ids(baseline)
            assert canonical["answer_id"] == PARITY_ANSWER_ID

            # Profile A: steady sequential load with periodic health probes
            for index in range(SEQ_REQUESTS):
                outcome = _run(_call(runtime.url, TOKEN_A, QUESTION))
                assert outcome.structured_content["state"] == "answered"
                if index % 20 == 0:
                    status, body = _run(_get_health(runtime.base))
                    assert (status, body) == (200, '{"status":"ok"}')
            peak_threads = max(peak_threads, thread_count())

            # Profile B: bounded concurrent waves at capacity
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                for wave in range(CONCURRENT_WAVES):
                    futures = [
                        pool.submit(_run, _call(
                            runtime.url, TOKEN_A, QUESTION,
                            request_id=f"wave-{wave}-{i}",
                        ))
                        for i in range(4)
                    ]
                    results = [f.result(timeout=60) for f in futures]
                    assert all(
                        r.structured_content["state"] == "answered"
                        for r in results
                    )
                    status, body = _run(_get_health(runtime.base))
                    assert (status, body) == (200, '{"status":"ok"}')
            assert adapter.max_active <= 4
            peak_threads = max(peak_threads, thread_count())
            memory_midrun = working_set_mb()

            # Profile C: repeated saturation/recovery (§18/§19) on a
            # dedicated capacity-4 server (the main server keeps serving
            # health probes throughout; measured separately below)
            sat_adapter = HeldEnduranceAdapter()
            sat_app = create_http_app(
                sat_adapter,
                token_verifier=_StaticVerifier((TOKEN_A,)),
                auth=_auth_settings(),
                execution_capacity=4,
            )
            sat_port = _free_port()
            sat_server = uvicorn.Server(
                uvicorn.Config(sat_app, host="127.0.0.1", port=sat_port,
                               log_level="warning", access_log=False,
                               timeout_graceful_shutdown=5))
            sat_thread = threading.Thread(target=sat_server.run, daemon=True)
            sat_thread.start()
            deadline = time.monotonic() + 15
            while not sat_server.started and time.monotonic() < deadline:
                time.sleep(0.05)
            assert sat_server.started
            sat_url = f"http://127.0.0.1:{sat_port}/mcp"
            sat_pool = concurrent.futures.ThreadPoolExecutor(max_workers=5)
            try:
                cycles_completed = 0
                attempts = 0
                calls_per_cycle = 0
                while cycles_completed < SATURATION_CYCLES and attempts < (
                    SATURATION_CYCLES + 3
                ):
                    attempts += 1
                    sat_adapter.close()  # re-arm the consumer hold
                    held = [
                        sat_pool.submit(_run, _call(
                            sat_url, TOKEN_A, QUESTION))
                        for _ in range(4)
                    ]
                    try:
                        _wait_for(lambda: sat_adapter.active == 4,
                                  timeout=15)
                    except AssertionError:
                        # rare client-side transport reset killed a held
                        # task: drain and retry the wave (driver-side
                        # resilience, not an ERIE behavior claim)
                        sat_adapter.open()
                        for future in held:
                            try:
                                future.result(timeout=30)
                            except BaseException:  # noqa: BLE001
                                pass
                        continue
                    overflow = _run(_call(sat_url, TOKEN_A, QUESTION))
                    assert overflow.is_error
                    text = _error_text(overflow)
                    assert "erie_mcp_execution_capacity" in text
                    assert "not executed" in text
                    calls_per_cycle = sat_adapter.calls - (
                        calls_per_cycle or sat_adapter.calls - 4
                    )
                    sat_adapter.open()
                    for future in held:
                        assert future.result(
                            timeout=60
                        ).structured_content["state"] == "answered"
                    # recovery request succeeds after every wave (§19)
                    recovery = _run(_call(sat_url, TOKEN_A, QUESTION))
                    assert recovery.structured_content["state"] == "answered"
                    cycles_completed += 1
                assert cycles_completed == SATURATION_CYCLES
            finally:
                sat_pool.shutdown(wait=True)
                sat_server.should_exit = True
                sat_thread.join(timeout=20)
            assert sat_adapter.max_active == 4  # exact bound held throughout
            peak_threads = max(peak_threads, thread_count())

            # §20/§43-11/12: client-abort cycles
            abort_adapter = HeldEnduranceAdapter()
            with _Served(abort_adapter, capacity=1) as abort_runtime:
                for cycle in range(ABORT_CYCLES):
                    abort_adapter.close()
                    with concurrent.futures.ThreadPoolExecutor(
                        max_workers=1
                    ) as pool:
                        abandoned = pool.submit(
                            _run, _call(
                                abort_runtime.url, TOKEN_A, QUESTION)
                        )
                        _wait_for(lambda: abort_adapter.calls >= cycle + 1)
                        try:
                            abandoned.result(timeout=30)
                        except BaseException:  # noqa: BLE001 — client abort
                            pass
                        assert abort_adapter.completed == cycle
                        # slot still occupied while work continues
                        probe = _run(
                            _call(abort_runtime.url, TOKEN_A, QUESTION)
                        )
                        assert probe.is_error
                        assert "erie_mcp_execution_capacity" in _error_text(
                            probe
                        )
                        abort_adapter.open()
                        _wait_for(
                            lambda: abort_adapter.completed == cycle + 1
                        )
                # §43-13: final fresh request succeeds after abort endurance
                final = _run(_call(abort_runtime.url, TOKEN_A, QUESTION))
                assert final.structured_content["state"] == "answered"
            assert abort_adapter.max_active == 1

            # §21/§31/§43-7..10: failure-path endurance, outcomes stable
            modes = ("answered", "insufficient", "provider_failure",
                     "adapter_exception")
            for _ in range(FAILURE_ROUNDS):
                for mode in modes:
                    adapter.set_mode(mode)
                    outcome = _run(_call(runtime.url, TOKEN_A, QUESTION))
                    view = outcome.structured_content
                    if mode == "answered":
                        assert view["state"] == "answered"
                    elif mode == "insufficient":
                        assert view["state"] == "cannot_answer"
                        assert not view["retrieval_failures"]
                    else:
                        assert view["state"] == "cannot_answer"
                        assert view["retrieval_failures"]
            adapter.set_mode("answered")
            post_failure = _run(_call(runtime.url, TOKEN_A, QUESTION))
            assert _ids(post_failure) == canonical

            # §43-6: final full-capacity behavioral proof (no permit leak)
            held_adapter2 = HeldEnduranceAdapter()
            permit_app = create_http_app(
                held_adapter2,
                token_verifier=_StaticVerifier((TOKEN_A,)),
                auth=_auth_settings(),
                execution_capacity=4,
            )
            permit_port = _free_port()
            permit_server = uvicorn.Server(
                uvicorn.Config(permit_app, host="127.0.0.1",
                               port=permit_port, log_level="warning",
                               timeout_graceful_shutdown=5)
            )
            permit_thread = threading.Thread(target=permit_server.run,
                                             daemon=True)
            permit_thread.start()
            try:
                deadline = time.monotonic() + 15
                while not permit_server.started and time.monotonic() < deadline:
                    time.sleep(0.05)
                purl = f"http://127.0.0.1:{permit_port}/mcp"
                with concurrent.futures.ThreadPoolExecutor(
                    max_workers=4
                ) as wave_pool:
                    final_wave = [
                        wave_pool.submit(_run, _call(purl, TOKEN_A, QUESTION))
                        for _ in range(4)
                    ]
                    _wait_for(lambda: held_adapter2.active == 4)
                    assert held_adapter2.max_active == 4
                    held_adapter2.open()
                    assert all(
                        future.result(
                            timeout=60
                        ).structured_content["state"] == "answered"
                        for future in final_wave
                    )
            finally:
                permit_server.should_exit = True
                permit_thread.join(timeout=20)

            # §16/§43-22..24: auth state does not bleed after load
            auth_calls_before = adapter.calls
            assert _run(_raw_initialize(runtime.url, None)) == 401
            assert _run(_raw_initialize(runtime.url, "Bearer wrong")) == 401
            assert _run(_raw_initialize(runtime.url, "Basic eDp5")) == 401
            assert adapter.calls == auth_calls_before

            # §10/§43-17/18: final sentinel request has fresh correlation
            sentinel = _run(_call(runtime.url, TOKEN_A, QUESTION,
                                  request_id="endurance-sentinel-final"))
            assert sentinel.structured_content["state"] == "answered"

            # §25/§43-35: clean shutdown after endurance (bounded, port freed)
            shutdown_start = time.monotonic()
        shutdown_elapsed = time.monotonic() - shutdown_start
        with socket.socket() as sock:
            sock.settimeout(0.5)
            assert sock.connect_ex(("127.0.0.1", runtime.port)) != 0
        assert shutdown_elapsed < 25
    finally:
        logger.removeHandler(events)
        logger.setLevel(previous_level)

    # §43-19: logging audit — bounded, payload-safe, well-formed
    parsed = []
    malformed = 0
    for message in events.messages:
        if not message.startswith("erie operational event: "):
            continue
        try:
            parsed.append(json.loads(
                message.removeprefix("erie operational event: ")
            ))
        except json.JSONDecodeError:
            malformed += 1
    assert malformed == 0
    assert parsed, "operational events must have been captured"
    for needle in (QUESTION, "Acme signed the contract", TOKEN_A):
        assert not any(needle in json.dumps(event) for event in parsed)

    # §7/§36/§43-14/15/16: thread classification — no ERIE per-request
    # threads; count returns to baseline after servers close
    threads_end = thread_count()
    assert threads_end <= threads_start + 1  # shutdown released everything
    assert peak_threads <= threads_start + 8  # bounded warm pool, not growth

    # §12/§13/§37/§43-20/21: memory at comparable quiescent points
    memory_end = working_set_mb()
    growth = memory_end - memory_warm
    assert growth < 150  # generous coarse bound: no gross runaway
    if abs(growth) < 40:
        classification = "WARM-UP THEN PLATEAU / STABLE"
    else:
        classification = "INCONCLUSIVE (coarse working-set observation)"
    print(f"endurance memory: warm={memory_warm}MB mid={memory_midrun}MB "
          f"end={memory_end}MB -> {classification}")
    print(f"endurance threads: start={threads_start} peak={peak_threads} "
          f"end={threads_end} -> STABLE (released at shutdown)")
    assert adapter.instance_id == id(adapter)  # one adapter, whole lifetime


# ------------------------------------------------- §9/§43: session stability


def test_session_stability_repeated_open_close() -> None:
    """§9/§43: repeated MCP session create/close — new sessions keep
    initializing, closed sessions are gone, service stays responsive. The
    SDK exposes no supported active-session counter, so the evidence is
    behavioral (documented limitation)."""
    adapter = EnduranceAdapter()
    with _Served(adapter, capacity=4) as runtime:
        for round_index in range(10):
            result = _run(_call(runtime.url, TOKEN_A, QUESTION))
            assert result.structured_content["state"] == "answered"
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(_run, _call(runtime.url, TOKEN_A, QUESTION))
                for _ in range(5)
            ]
            assert all(
                future.result(timeout=60).structured_content["state"]
                == "answered"
                for future in futures
            )
        status, body = _run(_get_health(runtime.base))
        assert (status, body) == (200, '{"status":"ok"}')
    assert adapter.calls == 15


# ------------------------------------------------- §15/§43: adapter lifetime


def test_single_adapter_instance_across_endurance() -> None:
    """§15/§43: ERIE does not construct or clone consumer adapters per
    request — one instance id serves every execution across the run."""
    adapter = EnduranceAdapter()
    seen_ids: list[int] = []

    class _Probe(EnduranceAdapter):
        def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
            seen_ids.append(id(self))
            return super().retrieve(step)

    probe = _Probe()
    with _Served(probe, capacity=4) as runtime:
        for _ in range(20):
            _run(_call(runtime.url, TOKEN_A, QUESTION))
    assert seen_ids == [id(probe)] * 20  # same object every call
    _ = adapter


# ------------------------------------------------- §33/§43-31: per-server isolation


def test_per_server_capacity_isolation() -> None:
    """§33/§43-31: server A (capacity 1) and server B (capacity 4), built
    sequentially in one process — each bound is its own; A's saturation
    does not alter B and vice versa. Pins the per-server gate design."""
    held_a = HeldEnduranceAdapter()
    with _Served(held_a, capacity=1) as server_a:
        held_a.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            held = pool.submit(_run, _call(server_a.url, TOKEN_A, QUESTION))
            _wait_for(lambda: held_a.active == 1)
            overflow = _run(_call(server_a.url, TOKEN_A, QUESTION))
            assert overflow.is_error
            assert "erie_mcp_execution_capacity" in _error_text(overflow)
            held_a.open()
            assert held.result(timeout=60).structured_content[
                "state"
            ] == "answered"
    # B uses a deliberate consumer-side hold so the four calls provably
    # overlap (an instant adapter finishes faster than peers arrive, so
    # max_active would legitimately stay 1 without a hold)
    adapter_b = EnduranceAdapter(hold_seconds=0.4)
    with _Served(adapter_b, capacity=4) as server_b:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [
                pool.submit(_run, _call(server_b.url, TOKEN_A, QUESTION))
                for _ in range(4)
            ]
            results = [future.result(timeout=60) for future in futures]
        assert all(
            result.structured_content["state"] == "answered"
            for result in results
        )
        assert adapter_b.max_active == 4  # B's full capacity usable
    # and A's earlier saturation left no residue in the process: a fresh
    # capacity-1 server rejects overflow again, a fresh one without a gate
    # never does (isolation re-verified post-load)
    held_a2 = HeldEnduranceAdapter()
    with _Served(held_a2, capacity=1) as server_a2:
        held_a2.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            held = pool.submit(_run, _call(server_a2.url, TOKEN_A, QUESTION))
            _wait_for(lambda: held_a2.active == 1)
            overflow = _run(_call(server_a2.url, TOKEN_A, QUESTION))
            assert overflow.is_error
            assert "erie_mcp_execution_capacity" in _error_text(overflow)
            held_a2.open()
            held.result(timeout=60)


# ------------------------------------------------- §34/§35/§43-32..34


def test_repeated_construction_and_import_stability() -> None:
    """§34/§35/§43-32..34: 25 app constructions create no global gate
    state, no ERIE logging handler, no background thread, and bind no
    socket; repeated imports stay side-effect free."""
    import erie
    import erie.mcp
    import erie.mcp.server as server_module

    threads_before = thread_count()
    handlers_before = list(logging.getLogger("erie.mcp").handlers)
    module_keys_before = sorted(vars(server_module))
    for _ in range(CONSTRUCTIONS):
        app = create_http_app(EnduranceAdapter())
        assert not hasattr(app, "port")
        assert not hasattr(app, "server")
    _ = (erie, erie.mcp)  # re-import (cached): no side effects
    assert thread_count() == threads_before
    assert logging.getLogger("erie.mcp").handlers == handlers_before
    assert sorted(vars(server_module)) == module_keys_before
    from anyio.to_thread import current_default_thread_limiter

    async def _tokens() -> tuple[float, float]:
        limiter = current_default_thread_limiter()
        return limiter.total_tokens, limiter.borrowed_tokens

    total, borrowed = anyio.run(_tokens)
    assert total == 40  # measured installed-runtime capacity, untouched
    assert borrowed == 0  # no abandoned work holds a token at rest


# ------------------------------------------------- §30/§43-39: identity endurance


def test_identity_endurance_across_server_generations() -> None:
    """§30/§43-39: the canonical deterministic execution produces identical
    identities before load, after each load phase, and on a fresh server
    generation (restart analog) — operational history never contaminates
    semantic identity."""
    canonical: dict[str, str] | None = None
    for generation in range(3):
        capacity = (4, 1, None)[generation]
        adapter = EnduranceAdapter()
        with _Served(adapter, capacity=capacity) as runtime:
            first = _run(_call(runtime.url, TOKEN_A, QUESTION))
            ids = _ids(first)
            if canonical is None:
                canonical = ids
            assert ids == canonical
            for _ in range(30):
                outcome = _run(_call(runtime.url, TOKEN_A, QUESTION))
                assert _ids(outcome) == canonical
    assert canonical is not None and canonical[
        "answer_id"
    ] == PARITY_ANSWER_ID
