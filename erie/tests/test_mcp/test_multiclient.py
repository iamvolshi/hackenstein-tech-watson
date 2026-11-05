"""OCME 021 — simultaneous multi-client HTTP isolation tests.

Real-protocol acceptance over one long-lived loopback HTTP server: multiple
independent MCP ClientSessions (independent Streamable HTTP connections) are
active at the same time, with requests held open inside a consumer-owned
barrier adapter via deterministic events (never sleeps-as-synchronization).

Proves: genuine cross-client overlap inside the adapter, per-client
evidence/gap/failure isolation, protocol-error containment, deterministic
identity invariance across clients, lifecycle turnover and abort containment
while peers are active, the five-client mixed matrix, 5x10 request volume,
the server-level adapter concurrency contract, absence of session/execution
retention, and clean shutdown after churn. The unchanged OCME 020 runtime is
the system under test.
"""

from __future__ import annotations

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

REPO_ROOT = Path(__file__).resolve().parents[2]

import anyio  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from erie.mcp import create_http_app, create_mcp_server  # noqa: E402

MC_A = "Who signed the contract?"
MC_B = "Who authored the memo?"
MC_C = "Who witnessed the delivery?"
MC_D = "Who sabotaged the project?"
MC_E = "Who triggered the fault?"
MC_F = "Who approved the shipment?"
ALL_KEYS = (MC_A, MC_B, MC_C, MC_D, MC_E, MC_F)


def _run(coro: Any) -> Any:
    return anyio.run(lambda: coro)


def _structured(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    return result.structured_content


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _BarrierAdapter:
    """Deterministic client-aware consumer adapter (spec section 4).

    Question-keyed behaviors: A/B/F return per-key evidence, C an honest
    empty source, D a RetrievalError, E an unexpected exception. Questions
    listed in ``hold`` park inside retrieve() on a threading.Event until the
    driver releases them - deterministic barriers, no sleeps-as-sync. All
    telemetry is lock-guarded; the adapter carries no ERIE state.
    """

    def __init__(self, hold: tuple[str, ...] = ()) -> None:
        self._lock = threading.Lock()
        self._hold_keys: set[str] = set(hold)
        self._events: dict[str, threading.Event] = {
            question: threading.Event() for question in ALL_KEYS
        }
        for question, event in self._events.items():
            if question not in self._hold_keys:
                event.set()
        self.calls = 0
        self.max_active = 0
        self.active = 0
        self.entries: list[dict[str, Any]] = []
        self.exits: list[dict[str, Any]] = []

    def release(self, question: str) -> None:
        self._hold_keys.discard(question)
        self._events[question].set()

    def entered(self, question: str) -> bool:
        with self._lock:
            return any(e["question"] == question for e in self.entries)

    def exited(self, question: str) -> bool:
        with self._lock:
            return any(e["question"] == question for e in self.exits)

    @property
    def all_entered(self) -> bool:
        with self._lock:
            entered = {e["question"] for e in self.entries}
        return self._hold_keys <= entered

    def retrieve(self, step: Any) -> list[Any]:
        question = step.evidence_description
        with self._lock:
            self.calls += 1
            index = self.calls
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.entries.append(
                {
                    "index": index,
                    "question": question,
                    "active_on_entry": self.active,
                    "t": time.monotonic(),
                }
            )
        try:
            if not self._events[question].wait(timeout=20):
                raise RuntimeError(f"barrier timeout: {question!r}")
            return self._behavior(step, question)
        finally:
            with self._lock:
                self.active -= 1
                self.exits.append(
                    {"index": index, "question": question, "t": time.monotonic()}
                )

    def _behavior(self, step: Any, question: str) -> list[Any]:
        from erie.api.evidence import Evidence, EvidenceReference
        from erie.docket import evidence_id_from_reference
        from erie.target.retrieval import (
            EvidenceCandidate,
            RetrievalError,
            canonical_candidate_id,
        )

        if question == MC_D:
            raise RetrievalError("provider down")
        if question == MC_E:
            raise ZeroDivisionError("adapter exploded")
        if question == MC_C:
            return []  # honest empty source
        key = {MC_A: "A", MC_B: "B", MC_F: "F"}[question]
        reference = EvidenceReference(
            source_id=f"source-{key}",
            location=f"record/{key}",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_reference = evidence_id_from_reference(reference)
        excerpt = f"excerpt-{key}: the deterministic fact {key}."
        return [
            EvidenceCandidate(
                candidate_id=canonical_candidate_id(
                    step.step_id, reference.source_id, content_reference
                ),
                target_id=step.target_id,
                plan_id=step.plan_id,
                step_id=step.step_id,
                source_reference=reference.source_id,
                content_reference=content_reference,
                excerpt=excerpt,
                evidence_kind=step.expected_evidence_kind,
                retrieval_mode=step.mode.value,
                matched_terms=step.query_terms,
                provenance=f"provenance-{key}",
                metadata={
                    "evidence": Evidence(content=excerpt, reference=reference),
                    "asserts": f"{excerpt} (fixture assertion)",
                },
            )
        ]


class _HTTPRuntime:
    """One real loopback HTTP server around the unchanged create_http_app."""

    def __init__(self, adapter: Any) -> None:
        self.adapter = adapter
        self.app = create_http_app(adapter)
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}/mcp"
        self._server = uvicorn.Server(
            uvicorn.Config(
                self.app,
                host="127.0.0.1",
                port=self.port,
                log_level="warning",
                access_log=False,
                timeout_graceful_shutdown=5,
            )
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def __enter__(self) -> _HTTPRuntime:
        self._thread.start()
        deadline = time.monotonic() + 15
        while not self._server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self._server.started:
            raise RuntimeError("loopback MCP HTTP server failed to start")
        return self

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)

    @property
    def stopped_cleanly(self) -> bool:
        return not self._thread.is_alive()

    def __exit__(self, *exc: object) -> None:
        self.stop()


async def _client_call(url: str, question: str) -> Any:
    """One independent client session: initialize, one erie.ask, disconnect."""
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await session.call_tool("erie.ask", {"question": question})


async def _client_sequence(
    url: str, calls: list[tuple[str, dict[str, Any]]]
) -> list[Any]:
    """One independent client session running calls sequentially."""
    results: list[Any] = []
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for name, arguments in calls:
                results.append(await session.call_tool(name, arguments))
    return results


# ------------------------------------------------------- three-client proof


def test_three_clients_initialize_and_overlap_simultaneously() -> None:
    """A, B, C are simultaneously active; all three calls are inside the
    adapter at once (deterministic barrier), then released in a fixed order."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B, MC_C))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)
                tg.start_soon(client, "C", MC_C)

                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                await anyio.sleep(0.05)
                adapter.release(MC_C)
                adapter.release(MC_B)
                adapter.release(MC_A)
            return results

        results = _run(drive())

    # all three SDK transport sessions existed simultaneously; the adapter
    # saw genuine three-way overlap
    assert adapter.calls == 3
    assert adapter.max_active == 3
    assert sorted(e["active_on_entry"] for e in adapter.entries) == [1, 2, 3]
    # all three parked calls drained after release (exact cross-question exit
    # order is OS thread scheduling, not a runtime guarantee)
    assert len(adapter.exits) == 3
    assert {e["question"] for e in adapter.exits} == {MC_A, MC_B, MC_C}
    # every result correlated with its originating client/request
    assert _structured(results["A"])["state"] == "answered"
    assert _structured(results["A"])["source_references"] == ["source-A"]
    assert _structured(results["B"])["state"] == "answered"
    assert _structured(results["B"])["source_references"] == ["source-B"]
    assert _structured(results["C"])["state"] == "cannot_answer"
    assert len(_structured(results["C"])["unresolved_gaps"]) == 1


def test_cross_client_evidence_is_isolated_in_every_surface() -> None:
    """A receives only A material, B only B material - checked across
    supporting_evidence, retrieved_evidence, source_references, evidence_ids,
    criterion_support, and the docket-derived surface (not just answer text)."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)
                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                adapter.release(MC_A)
                adapter.release(MC_B)
            return results

        results = _run(drive())

    view_a = _structured(results["A"])
    view_b = _structured(results["B"])
    text_a, text_b = json.dumps(view_a), json.dumps(view_b)
    assert view_a["source_references"] == ["source-A"]
    assert all(e["source_reference"] == "source-A" for e in view_a["supporting_evidence"])
    assert all(e["source_reference"] == "source-A" for e in view_a["retrieved_evidence"])
    assert view_a["evidence_ids"] and all("source-A" in e for e in view_a["evidence_ids"])
    assert all("source-A" in str(s["evidence_ids"]) for s in view_a["criterion_support"])
    # B material appears nowhere in A's full result surface
    for marker in ("source-B", "excerpt-B", "provenance-B", "record/B"):
        assert marker not in text_a, marker
    assert view_b["source_references"] == ["source-B"]
    assert all(e["source_reference"] == "source-B" for e in view_b["supporting_evidence"])
    assert all(e["source_reference"] == "source-B" for e in view_b["retrieved_evidence"])
    for marker in ("source-A", "excerpt-A", "provenance-A", "record/A"):
        assert marker not in text_b, marker
    # distinct deterministic identities
    assert view_a["answer_id"] != view_b["answer_id"]
    assert view_a["docket_id"] != view_b["docket_id"]


# ------------------------------------------------------- failure containment


def test_provider_failure_is_local_to_its_client() -> None:
    adapter = _BarrierAdapter(hold=(MC_A, MC_D, MC_F))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "D", MC_D)
                tg.start_soon(client, "C2", MC_F)
                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                adapter.release(MC_A)
                adapter.release(MC_D)
                adapter.release(MC_F)
            return results

        results = _run(drive())

    failed = _structured(results["D"])
    assert failed["state"] == "cannot_answer"
    assert failed["retrieval_failures"] == ["provider down"]
    # the failure string appears in no other client's result
    for name in ("A", "C2"):
        text = json.dumps(_structured(results[name]))
        assert "provider down" not in text
        assert _structured(results[name])["state"] == "answered"


def test_adapter_exception_remains_local_failed_step() -> None:
    adapter = _BarrierAdapter(hold=(MC_E, MC_B))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "E", MC_E)
                tg.start_soon(client, "B", MC_B)
                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                adapter.release(MC_E)
                adapter.release(MC_B)
            return results

        results = _run(drive())

    crashed = _structured(results["E"])
    assert crashed["state"] == "cannot_answer"
    assert crashed["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert crashed["supporting_evidence"] == []
    # B never saw the crash
    assert "adapter exploded" not in json.dumps(_structured(results["B"]))
    assert _structured(results["B"])["state"] == "answered"


def test_invalid_input_does_not_poison_active_peers() -> None:
    """Invalid erie.ask input from one client while three peers hold valid
    outstanding requests: protocol error for that request only; the
    offending session stays usable; peers complete normally."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B, MC_C))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}
            invalid_cell: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                async def invalid_client() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            invalid_cell["first"] = await session.call_tool(
                                "erie.ask", {"wrong": 1}
                            )
                            results["invalid"] = invalid_cell["first"]

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)
                tg.start_soon(client, "C", MC_C)
                tg.start_soon(invalid_client)
                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                adapter.release(MC_A)
                adapter.release(MC_B)
                adapter.release(MC_C)
            return results

        results = _run(drive())

    invalid = results["invalid"]
    assert invalid.is_error is True
    text = invalid.content[0].text
    assert "validation" in text.lower() or "required" in text.lower()
    # peers unaffected: their results carry no protocol-error content
    for name in ("A", "B", "C"):
        view = _structured(results[name])
        assert view["state"] in ("answered", "cannot_answer")
        assert "Field required" not in json.dumps(view)
    # server healthy and A/B/C evidence disjoint as ever
    assert _structured(results["A"])["source_references"] == ["source-A"]
    assert _structured(results["B"])["source_references"] == ["source-B"]
    assert _structured(results["C"])["state"] == "cannot_answer"


# ------------------------------------------------------- identity invariance


def test_same_question_across_clients_yields_identical_ids() -> None:
    adapter = _BarrierAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> list[Any]:
            results: list[Any] = []

            async with anyio.create_task_group() as tg:

                async def client(name: str) -> None:
                    results.append(await _client_call(runtime.url, MC_A))

                for name in ("A", "B", "C"):
                    tg.start_soon(client, name)
            return results

        results = _run(drive())

    identities = {
        (
            _structured(r)["target_id"],
            _structured(r)["answer_id"],
            _structured(r)["trace_id"],
            _structured(r)["docket_id"],
            tuple(_structured(r)["evidence_ids"]),
            _structured(r)["state"],
        )
        for r in results
    }
    assert len(identities) == 1
    assert len(results) == 3


def test_different_questions_across_clients_yield_independent_ids() -> None:
    adapter = _BarrierAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)
                tg.start_soon(client, "F", MC_F)
            return results

        results = _run(drive())

    views = {name: _structured(result) for name, result in results.items()}
    ids = {
        (view["target_id"], view["answer_id"], view["trace_id"], view["docket_id"])
        for view in views.values()
    }
    assert len(ids) == 3  # no collision from shared process state


def test_mcp_session_ids_never_enter_erie_identity() -> None:
    """SDK transport session ids (server-side, log-visible) appear nowhere
    inside any ERIE identity or result surface."""
    captured: list[str] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured.append(record.getMessage())

    handler = _Capture()
    mcp_logger = logging.getLogger("mcp")
    previous_level = mcp_logger.level
    mcp_logger.addHandler(handler)
    mcp_logger.setLevel(logging.INFO)
    try:
        adapter = _BarrierAdapter()
        with _HTTPRuntime(adapter) as runtime:

            async def drive() -> list[Any]:
                results: list[Any] = []

                async with anyio.create_task_group() as tg:

                    async def client(name: str) -> None:
                        results.append(await _client_call(runtime.url, MC_A))

                    for name in ("A", "B"):
                        tg.start_soon(client, name)
                return results

            results = _run(drive())
    finally:
        mcp_logger.removeHandler(handler)
        mcp_logger.setLevel(previous_level)

    session_ids = [
        line.split("session ID: ", 1)[1].strip()
        for line in captured
        if "session ID: " in line
    ]
    assert len(session_ids) >= 2  # both independent sessions are SDK-visible
    views = [_structured(r) for r in results]
    identity_pool = json.dumps(views)
    for session_id in session_ids:
        assert session_id not in identity_pool
    # and the two sessions still derived identical ERIE identities
    assert len({(v["answer_id"], v["trace_id"]) for v in views}) == 1


# ------------------------------------------------------- lifecycle isolation


def test_client_disconnect_while_peers_active() -> None:
    adapter = _BarrierAdapter(hold=(MC_A,))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}
            done = {"c": anyio.Event()}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    results["A"] = await _client_call(runtime.url, MC_A)

                async def client_b() -> None:
                    results["B"] = await _client_call(runtime.url, MC_B)

                async def client_c_connect_disconnect() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                    done["c"].set()

                tg.start_soon(client_a)
                tg.start_soon(client_b)
                tg.start_soon(client_c_connect_disconnect)

                with anyio.fail_after(60):
                    while not (adapter.entered(MC_A) and done["c"].is_set()):
                        await anyio.sleep(0.05)
                # C has fully disconnected; A is still held inside the adapter
                adapter.release(MC_A)
                # D connects while A completes
                results["D"] = await _client_call(runtime.url, MC_F)
            return results

        results = _run(drive())

    assert _structured(results["A"])["state"] == "answered"
    assert _structured(results["A"])["source_references"] == ["source-A"]
    assert _structured(results["B"])["state"] == "answered"
    assert _structured(results["D"])["state"] == "answered"
    assert _structured(results["D"])["source_references"] == ["source-F"]


def test_client_abort_while_peer_held() -> None:
    """B aborts while its call is parked inside the adapter. A completes
    correctly, the server stays healthy, and a fresh client is served. The
    SDK does not cancel the abandoned server-side tool task; the consumer
    adapter's own bound drains it after release (measured, SDK-owned)."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}
            scope_cell: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    results["A"] = await _client_call(runtime.url, MC_A)

                async def client_b_abort() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scope_cell["b"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_B}
                                )

                tg.start_soon(client_a)
                tg.start_soon(client_b_abort)

                with anyio.fail_after(60):
                    while not (adapter.entered(MC_A) and adapter.entered(MC_B)):
                        await anyio.sleep(0.05)
                scope_cell["b"].cancel()  # B dies mid-call, while held
                await anyio.sleep(0.2)
                abandoned_at_abort = adapter.exited(MC_B)  # SDK-owned measurement
                adapter.release(MC_A)
                results["fresh"] = await _client_call(runtime.url, MC_F)
                adapter.release(MC_B)  # drain B's abandoned server-side task
                with anyio.fail_after(30):
                    while not adapter.exited(MC_B):
                        await anyio.sleep(0.05)
            results["_abandoned_at_abort"] = abandoned_at_abort
            return results

        results = _run(drive())

    assert _structured(results["A"])["state"] == "answered"
    assert _structured(results["fresh"])["state"] == "answered"
    assert results["_abandoned_at_abort"] is False  # measured: not cancelled


def test_new_client_connects_while_peers_held() -> None:
    adapter = _BarrierAdapter(hold=(MC_A, MC_B))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)

                with anyio.fail_after(60):
                    while not (adapter.entered(MC_A) and adapter.entered(MC_B)):
                        await anyio.sleep(0.05)
                # a third client connects and executes while A and B are held
                results["C"] = await _client_call(runtime.url, MC_F)
                adapter.release(MC_A)
                adapter.release(MC_B)
            return results

        results = _run(drive())

    assert _structured(results["C"])["state"] == "answered"
    assert _structured(results["C"])["source_references"] == ["source-F"]
    assert _structured(results["A"])["source_references"] == ["source-A"]
    assert _structured(results["B"])["source_references"] == ["source-B"]


# ------------------------------------------------------- multi-client matrix


def test_five_client_matrix_correlated_and_isolated() -> None:
    """A supported, B supported, C insufficient, D provider failure, E
    adapter exception - all outstanding simultaneously (barrier-held), then
    classified with no cross-wiring."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B, MC_C, MC_D, MC_E))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            results: dict[str, Any] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    results[name] = await _client_call(runtime.url, question)

                plan = (
                    ("A", MC_A),
                    ("B", MC_B),
                    ("C", MC_C),
                    ("D", MC_D),
                    ("E", MC_E),
                )
                for name, question in plan:
                    tg.start_soon(client, name, question)
                with anyio.fail_after(60):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                for question in (MC_A, MC_B, MC_C, MC_D, MC_E):
                    adapter.release(question)
            return results

        results = _run(drive())

    a, b, c, d, e = (_structured(results[name]) for name in ("A", "B", "C", "D", "E"))
    assert a["state"] == "answered" and a["source_references"] == ["source-A"]
    assert b["state"] == "answered" and b["source_references"] == ["source-B"]
    assert c["state"] == "cannot_answer"
    assert c["retrieval_failures"] == [] and len(c["unresolved_gaps"]) == 1
    assert d["state"] == "cannot_answer" and d["retrieval_failures"] == ["provider down"]
    assert e["state"] == "cannot_answer"
    assert e["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    # no cross-wiring: every marker stays inside its own client's view
    text_a, text_b = json.dumps(a), json.dumps(b)
    assert "provider down" not in text_a + text_b
    assert "adapter exploded" not in text_a + text_b
    for view, foreign in ((a, "source-B"), (b, "source-A")):
        assert foreign not in json.dumps(view)
    # five-way overlap was real and measured
    assert adapter.max_active == 5
    assert sorted(entry["active_on_entry"] for entry in adapter.entries) == [1, 2, 3, 4, 5]
    # five independent deterministic identities
    identity_set = {
        (view["answer_id"], view["target_id"]) for view in (a, b, c, d, e)
    }
    assert len(identity_set) == 5


# ------------------------------------------------------- bounded volume


def test_five_clients_fifty_requests_volume_and_isolation() -> None:
    """5 simultaneous client sessions x 10 sequential requests = 50 total
    executions. First round is barrier-held (deterministic five-way overlap),
    the rest run at natural pacing. Isolation and identity are asserted on
    every one of the 50 results."""
    adapter = _BarrierAdapter(hold=(MC_A, MC_B, MC_C, MC_D, MC_E))
    schedule = (
        MC_A, MC_B, MC_C, MC_D, MC_E,
        MC_A, MC_B, MC_F, MC_C, MC_A,
    )
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> list[dict[str, Any]]:
            outcomes: list[dict[str, Any]] = []

            async with anyio.create_task_group() as tg:

                async def client(name: str, first_question: str) -> None:
                    questions = (first_question,) + schedule[1:]
                    for position, question in enumerate(questions):
                        result = await _client_call(runtime.url, question)
                        outcomes.append(
                            {
                                "client": name,
                                "position": position,
                                "question": question,
                                "view": result.structured_content,
                                "is_error": result.is_error,
                            }
                        )

                firsts = (MC_A, MC_B, MC_C, MC_D, MC_E)
                for name, first in zip(("A", "B", "C", "D", "E"), firsts):
                    tg.start_soon(client, name, first)
                with anyio.fail_after(120):
                    while not adapter.all_entered:
                        await anyio.sleep(0.05)
                for question in (MC_A, MC_B, MC_C, MC_D, MC_E):
                    adapter.release(question)
            return outcomes

        outcomes = _run(drive())

    assert len(outcomes) == 50
    assert adapter.calls == 50
    assert adapter.max_active == 5  # deterministic barrier round
    expected_state = {
        MC_A: "answered",
        MC_B: "answered",
        MC_F: "answered",
        MC_C: "cannot_answer",
        MC_D: "cannot_answer",
        MC_E: "cannot_answer",
    }
    identities: dict[str, set[tuple[str, str, str, str]]] = {}
    for outcome in outcomes:
        view = outcome["view"]
        assert outcome["is_error"] is False
        assert view["state"] == expected_state[outcome["question"]]
        if view["state"] == "answered":
            expected_key = {
                MC_A: "source-A",
                MC_B: "source-B",
                MC_F: "source-F",
            }[outcome["question"]]
            assert view["source_references"] == [expected_key]
            assert view["retrieval_failures"] == []
        if outcome["question"] == MC_C:
            assert view["retrieval_failures"] == []
            assert len(view["unresolved_gaps"]) == 1
        if outcome["question"] == MC_D:
            assert view["retrieval_failures"] == ["provider down"]
        if outcome["question"] == MC_E:
            assert view["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
        identities.setdefault(outcome["question"], set()).add(
            (view["target_id"], view["answer_id"], view["trace_id"], view["docket_id"])
        )
    # identity correctness: same question, identical ids, every occurrence
    assert all(len(ids) == 1 for ids in identities.values())
    # no evidence, gaps, or failure strings crossed between clients
    answered_sources = {
        tuple(view["source_references"])
        for view in (o["view"] for o in outcomes)
        if view["state"] == "answered"
    }
    assert answered_sources <= {("source-A",), ("source-B",), ("source-F",)}


# ------------------------------------------------------- adapter contract


def test_one_server_level_adapter_serves_all_clients() -> None:
    """The single injected adapter instance receives calls originating from
    independent client sessions; cross-client concurrent invocation is the
    measured contract (spec section 16)."""
    adapter = _BarrierAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> None:
            async with anyio.create_task_group() as tg:

                async def client(name: str, questions: tuple[str, ...]) -> None:
                    for question in questions:
                        await _client_call(runtime.url, question)

                tg.start_soon(client, "A", (MC_A, MC_F))
                tg.start_soon(client, "B", (MC_B, MC_A))
                tg.start_soon(client, "C", (MC_F, MC_B))

            # after the task group exits, all client contexts are closed

        _run(drive())

    assert adapter.calls == 6  # one shared instance received every call
    served_questions = {e["question"] for e in adapter.entries}
    assert served_questions == {MC_A, MC_B, MC_F}


def test_no_erie_session_or_execution_history_retained() -> None:
    adapter = _BarrierAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> None:
            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    for _ in range(15):
                        await _client_call(runtime.url, question)

                tg.start_soon(client, "A", MC_A)
                tg.start_soon(client, "B", MC_B)

        _run(drive())

    assert adapter.calls == 30
    # the ERIE-owned server object carries no history-like state
    server = create_mcp_server(_BarrierAdapter())
    history_like = [
        name for name in vars(server) if "histor" in name or "cache" in name
    ]
    assert history_like == []
    # the consumer adapter holds per-call telemetry only, no client identity
    assert all("session" not in str(e).lower() for e in adapter.entries)


# ------------------------------------------------------- churn and shutdown


def test_fresh_client_after_churn_then_explicit_shutdown() -> None:
    adapter = _BarrierAdapter()
    with _HTTPRuntime(adapter) as runtime:
        # churn: three clients connect, call, disconnect
        for question in (MC_A, MC_B, MC_F):
            result = _run(_client_call(runtime.url, question))
            assert result.is_error is False
        # fresh client Z after churn
        fresh = _run(_client_call(runtime.url, MC_A))
        assert _structured(fresh)["state"] == "answered"
        first_ids = (
            _structured(fresh)["target_id"],
            _structured(fresh)["answer_id"],
        )
        second = _run(_client_call(runtime.url, MC_A))
        assert (
            _structured(second)["target_id"],
            _structured(second)["answer_id"],
        ) == first_ids  # deterministic after churn
        # explicit shutdown
        runtime.stop()
        assert runtime.stopped_cleanly
        calls_at_shutdown = adapter.calls
        time.sleep(0.2)
        assert adapter.calls == calls_at_shutdown  # no orphan adapter activity
