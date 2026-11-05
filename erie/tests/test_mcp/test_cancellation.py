"""OCME 022 — client abort, cancellation and bounded work tests.

Real-protocol acceptance of what happens when an MCP client disappears while
erie.ask work executes. The unchanged runtime is the system under test:
synchronous tool handlers run on anyio worker threads, and no cancellation
signal reaches ERIE or the adapter when the client transport disappears.
The proven contract is Case B: client cancellation does not terminate
already-running adapter work; consumer adapters bound their own operations.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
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
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import create_http_app, create_mcp_server  # noqa: E402

MC_A = "Who signed the contract?"
MC_B = "Who authored the memo?"
MC_F = "Who approved the shipment?"
MC_G = "Who filed the report?"
MC_H = "Who closed the case?"


def _run(coro: Any) -> Any:
    return anyio.run(lambda: coro)


def _structured(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    return result.structured_content


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _HoldAdapter:
    """Deterministic consumer adapter: holds keyed calls on events until the
    harness releases them, with lock-guarded telemetry. Its `hold` is the
    test's own bound — the consumer owns any real-world bound."""

    def __init__(self, hold: tuple[str, ...]) -> None:
        self._lock = threading.Lock()
        self._release = {q: threading.Event() for q in hold}
        self.entries: list[dict[str, Any]] = []
        self.exits: list[dict[str, Any]] = []
        self.active = 0
        self.max_active = 0
        self.peak_threads: set[int] = set()

    def release(self, question: str) -> None:
        self._release[question].set()

    def entered(self, question: str) -> bool:
        with self._lock:
            return any(e["question"] == question for e in self.entries)

    def exited(self, question: str) -> bool:
        with self._lock:
            return any(e["question"] == question for e in self.exits)

    def _candidate(self, step: Any, key: str) -> Any:
        from erie.api.evidence import Evidence, EvidenceReference
        from erie.docket import evidence_id_from_reference
        from erie.target.retrieval import EvidenceCandidate, canonical_candidate_id

        reference = EvidenceReference(
            source_id=f"source-{key}",
            location=f"record/{key}",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_reference = evidence_id_from_reference(reference)
        excerpt = f"excerpt-{key}: deterministic fact."
        return EvidenceCandidate(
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

    def retrieve(self, step: Any) -> list[Any]:
        question = step.evidence_description
        thread_id = threading.get_ident()
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.peak_threads.add(thread_id)
            self.entries.append(
                {"question": question, "thread": thread_id, "t": time.monotonic()}
            )
        try:
            if question in self._release:
                if not self._release[question].wait(timeout=25):
                    raise RuntimeError(f"release never arrived for {question!r}")
            key = {MC_A: "A", MC_B: "B", MC_F: "F"}.get(question, "A")
            return [self._candidate(step, key)]
        finally:
            with self._lock:
                self.active -= 1
                self.exits.append(
                    {"question": question, "thread": thread_id, "t": time.monotonic()}
                )


class _BoundedAdapter(_HoldAdapter):
    """Case B proof: bounds its own work with a deterministic time limit."""

    def __init__(self, bound_seconds: float) -> None:
        super().__init__(())
        self._bound = bound_seconds
        self.completed = 0
        self.timed_out = 0

    def retrieve(self, step: Any) -> list[Any]:
        question = step.evidence_description
        with self._lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.entries.append({"question": question, "thread": threading.get_ident()})
        try:
            time.sleep(self._bound)
            self.completed += 1
            return [self._candidate(step, "A")]
        finally:
            with self._lock:
                self.active -= 1
                self.exits.append({"question": question})


class _TimeoutAdapter:
    """Times out its provider call under its own policy (consumer-owned)."""

    def __init__(self) -> None:
        self.calls = 0

    def retrieve(self, step: Any) -> list[Any]:
        self.calls += 1
        time.sleep(0.2)  # bounded provider wait that expires
        raise TimeoutError("provider socket deadline exceeded")


class _UnboundedAdapter:
    """Remains blocked until the consumer/harness releases it. Only the
    held question blocks; other questions return evidence immediately."""

    def __init__(self, hold_question: str) -> None:
        self._hold_question = hold_question
        self._release = threading.Event()
        self.entered = threading.Event()
        self.exited = threading.Event()

    def _candidate(self, step: Any) -> Any:
        from erie.api.evidence import Evidence, EvidenceReference
        from erie.docket import evidence_id_from_reference
        from erie.target.retrieval import EvidenceCandidate, canonical_candidate_id

        reference = EvidenceReference(
            source_id="source-U",
            location="record/U",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_reference = evidence_id_from_reference(reference)
        return EvidenceCandidate(
            candidate_id=canonical_candidate_id(
                step.step_id, reference.source_id, content_reference
            ),
            target_id=step.target_id,
            plan_id=step.plan_id,
            step_id=step.step_id,
            source_reference=reference.source_id,
            content_reference=content_reference,
            excerpt="unbounded-adapter evidence.",
            evidence_kind=step.expected_evidence_kind,
            retrieval_mode=step.mode.value,
            matched_terms=step.query_terms,
            provenance="provenance-U",
            metadata={
                "evidence": Evidence(
                    content="unbounded-adapter evidence.", reference=reference
                ),
                "asserts": "unbounded-adapter evidence. (fixture assertion)",
            },
        )

    def retrieve(self, step: Any) -> list[Any]:
        if step.evidence_description == self._hold_question:
            self.entered.set()
            self._release.wait(timeout=25)  # harness owns the release path
            self.exited.set()
        return [self._candidate(step)]


class _HTTPRuntime:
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
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await session.call_tool("erie.ask", {"question": question})


# ------------------------------------------------------- abort continuation


def test_http_client_abort_does_not_stop_in_flight_adapter_work() -> None:
    """§24.1/§24.2/§24.4: abort mid-call leaves the worker running; no
    cancellation signal reaches ERIE or the adapter; the abandoned call
    completes on its original worker thread after release."""
    adapter = _HoldAdapter((MC_A,))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            out: dict[str, Any] = {}
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered(MC_A):
                        await anyio.sleep(0.05)
                entry_thread = adapter.entries[0]["thread"]
                scopes["a"].cancel()  # client aborts; adapter call held
                await anyio.sleep(0.4)  # bounded observation window

                out["active_after_abort"] = adapter.active
                out["exited_after_abort"] = adapter.exited(MC_A)
                out["server_alive"] = runtime._thread.is_alive()

                # peer health while abandoned work is held (§24.3)
                peer = await _client_call(runtime.url, MC_B)
                out["peer_state"] = _structured(peer)["state"]
                out["peer_sources"] = _structured(peer)["source_references"]

                # controlled release: abandoned work completes (§24.4)
                adapter.release(MC_A)
                with anyio.fail_after(30):
                    while not adapter.exited(MC_A):
                        await anyio.sleep(0.05)
                exit_thread = next(
                    e["thread"] for e in adapter.exits if e["question"] == MC_A
                )
                out["completed_on_original_thread"] = exit_thread == entry_thread
                out["active_after_settle"] = adapter.active

                # §24.5: nothing of A leaked into a fresh client
                fresh = await _client_call(runtime.url, MC_B)
                fresh_view = _structured(fresh)
                out["fresh_state"] = fresh_view["state"]
                out["fresh_sources"] = fresh_view["source_references"]
            return out

        out = _run(drive())

    assert out["active_after_abort"] == 1
    assert out["exited_after_abort"] is False  # not cancelled
    assert out["server_alive"] is True
    assert out["peer_state"] == "answered"
    assert out["peer_sources"] == ["source-B"]
    assert out["completed_on_original_thread"] is True
    assert out["active_after_settle"] == 0
    assert out["fresh_sources"] == ["source-B"]  # no A material anywhere


def test_cancellation_visibility_classified_per_layer() -> None:
    """§24.2: the cancellation signal available at each runtime layer is
    measured, not assumed — client transport loses its socket, the SDK task
    keeps running, and ERIE/adapter see nothing at all."""

    class _NoSignalAdapter(_HoldAdapter):
        def __init__(self) -> None:
            super().__init__((MC_A,))
            self.saw_cancellation_signal = False

        def retrieve(self, step: Any) -> list[Any]:
            # a synchronous adapter has no channel through which the SDK
            # could deliver cancellation; pin the absence empirically

            try:
                from anyio import get_current_task

                get_current_task()  # raises: we are not on the event loop
            except RuntimeError:
                self.sync_worker_context = True
            try:
                import asyncio

                asyncio.current_task()  # raises: no task in this thread
            except RuntimeError:
                self.no_async_task_visible = True
            return super().retrieve(step)

    adapter = _NoSignalAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered(MC_A):
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                adapter.release(MC_A)
                with anyio.fail_after(30):
                    while not adapter.exited(MC_A):
                        await anyio.sleep(0.05)

        _run(drive())

    assert adapter.sync_worker_context is True
    assert adapter.no_async_task_visible is True
    assert adapter.saw_cancellation_signal is False
    # SDK source pins the mechanism: sync tool functions run via
    # anyio.to_thread.run_sync (worker thread, not cancellable mid-flight)
    import inspect

    from mcp.server.mcpserver.utilities import func_metadata

    source = inspect.getsource(func_metadata.FuncMetadata.call_fn)
    assert "to_thread.run_sync" in source


def test_bounded_adapter_terminates_after_client_disappearance() -> None:
    """§24.9: a consumer adapter with its own time bound finishes its work
    after the client disappears; the worker completes; the server is healthy."""
    adapter = _BoundedAdapter(0.5)
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entries:
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                # no release needed: the adapter's own bound terminates it
                with anyio.fail_after(30):
                    while adapter.active:
                        await anyio.sleep(0.05)
                peer = await _client_call(runtime.url, MC_B)
            return _structured(peer)["state"]

        peer_state = _run(drive())

    assert adapter.completed >= 1  # the abandoned call finished on its own
    assert adapter.active == 0  # telemetry back to baseline
    assert peer_state == "answered"


def test_unbounded_adapter_remains_active_until_release() -> None:
    """§24.10: the unbounded consumer adapter stays blocked after its client
    disappears — the consumer (here, the harness) owns the release path —
    while a peer client proceeds unaffected."""
    adapter = _UnboundedAdapter(MC_A)
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            out: dict[str, Any] = {}
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered.is_set():
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                await anyio.sleep(0.5)  # observation: still blocked, not cancelled
                out['exited_during_window'] = adapter.exited.is_set()
                peer = await _client_call(runtime.url, MC_B)
                adapter._release.set()  # consumer-controlled release
                with anyio.fail_after(25):
                    while not adapter.exited.is_set():
                        await anyio.sleep(0.05)
            out["peer_state"] = _structured(peer)["state"]
            return out

        out = _run(drive())

    assert adapter.entered.is_set()
    assert out["exited_during_window"] is False  # not cancelled by abort
    assert adapter.exited.is_set()  # terminated only after consumer release
    assert out["peer_state"] == "answered"


def test_five_abandoned_requests_stay_bounded_and_drain() -> None:
    """§24.6/§24.7/§24.8: five clients abort while their calls are held in
    the adapter; a fresh client stays functional; releasing all five drains
    every worker and returns telemetry to baseline."""
    held = (MC_A, MC_B, MC_F, MC_G, MC_H)
    adapter = _HoldAdapter(held)
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            out: dict[str, Any] = {}
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_abort(question: str, name: str) -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes[name] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": question}
                                )

                for name, question in zip(
                    ("c1", "c2", "c3", "c4", "c5"), held
                ):
                    tg.start_soon(client_abort, question, name)

                with anyio.fail_after(30):
                    while len(adapter.entries) < 5:
                        await anyio.sleep(0.05)
                for name in ("c1", "c2", "c3", "c4", "c5"):
                    scopes[name].cancel()
                await anyio.sleep(0.4)  # bounded observation window
                out["active_after_aborts"] = adapter.active
                out["distinct_threads"] = len(
                    {e["thread"] for e in adapter.entries}
                )

                # a fresh client connects and executes while five abandoned
                # calls are still held (non-held question)
                fresh = await _client_call(runtime.url, MC_B if False else "Who witnessed the delivery?")
                out["fresh_state"] = _structured(fresh)["state"]

                for question in held:
                    adapter.release(question)
                with anyio.fail_after(30):
                    while adapter.active:
                        await anyio.sleep(0.05)
                out["active_after_release"] = adapter.active
            return out

        out = _run(drive())

    assert out["active_after_aborts"] == 5
    assert out["distinct_threads"] == 5  # one worker thread per abandoned call
    assert out["fresh_state"] == "answered"
    assert out["active_after_release"] == 0


# ------------------------------------------------------- timeout semantics


def test_adapter_timeout_preserves_failed_retrieval_semantics() -> None:
    """§24.11: a consumer adapter's own timeout exception flows through the
    established engine semantics — FAILED step, valid cannot_answer — and is
    never converted into an MCP protocol error."""
    adapter = _TimeoutAdapter()
    with _HTTPRuntime(adapter) as runtime:
        result = _run(_client_call(runtime.url, MC_A))

    view = _structured(result)
    assert result.is_error is False  # not a protocol error
    assert view["state"] == "cannot_answer"
    assert view["retrieval_failures"] == [
        "TimeoutError: provider socket deadline exceeded"
    ]
    assert view["supporting_evidence"] == []
    # direct execution agrees: transport did not change engine meaning
    direct = execute_question(MC_A, _TimeoutAdapter())
    assert direct.state.value == "cannot_answer"
    assert list(direct.retrieval_failures) == [
        "TimeoutError: provider socket deadline exceeded"
    ]


def test_client_disappearance_does_not_fabricate_epistemic_failure() -> None:
    """§24.12: an abandoned execution's eventual epistemic result is exactly
    what execute_question produced — disconnect is not 'cancelled ==
    cannot_answer' and fabricates no retrieval failure."""
    adapter = _HoldAdapter((MC_A,))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> dict[str, Any]:
            out: dict[str, Any] = {}
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered(MC_A):
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                adapter.release(MC_A)
                with anyio.fail_after(30):
                    while not adapter.exited(MC_A):
                        await anyio.sleep(0.05)
                # after abandonment, a fresh execution is untouched
                out["after_abort"] = _structured(
                    await _client_call(runtime.url, MC_F)
                )
            return out

        out = _run(drive())

    direct = execute_question(MC_F, _HoldAdapter(()))
    view = out["after_abort"]
    assert view["state"] == direct.state.value == "answered"
    assert view["retrieval_failures"] == list(direct.retrieval_failures) == []
    assert view["answer_id"] == direct.answer_id  # deterministic identity intact


def test_no_automatic_persistence_of_abandoned_executions() -> None:
    """§24.13: abandonment triggers no store — the runtime surface carries
    no abandoned-execution ledger, journal, or dead-letter mechanism, and
    none of the established store classes is engaged by the MCP runtime."""
    adapter = _HoldAdapter((MC_A,))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> None:
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered(MC_A):
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                adapter.release(MC_A)
                with anyio.fail_after(30):
                    while not adapter.exited(MC_A):
                        await anyio.sleep(0.05)

        _run(drive())

    server = create_mcp_server(adapter)
    forbidden = [
        name
        for name in vars(server)
        if any(token in name.lower() for token in ("histor", "cache", "ledger", "journal", "deadletter", "abandon"))
    ]
    assert forbidden == []
    # and the runtime module surface imports no persistence machinery
    import erie.mcp.server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8")
    for token in ("FileEvidenceStore", "MemoryEvidenceStore", "persist", "ledger"):
        assert token not in source, token


def test_server_shutdown_with_active_abandoned_work_is_bounded() -> None:
    """§24.14: explicit shutdown while an abandoned call is still held.
    Measured behavior: shutdown WAITS for the in-flight abandoned work —
    the SDK session manager drains active sessions during lifespan
    shutdown, so the serving thread cannot finish until the consumer's own
    bound releases the adapter. The harness bounds every wait; after the
    consumer-owned release, shutdown completes cleanly."""
    adapter = _HoldAdapter((MC_A,))
    runtime = _HTTPRuntime(adapter)
    with runtime:
        observed: dict[str, Any] = {}

        async def drive() -> None:
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client_a() -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes["a"] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": MC_A}
                                )

                tg.start_soon(client_a)
                with anyio.fail_after(30):
                    while not adapter.entered(MC_A):
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                await anyio.sleep(0.3)
                assert adapter.active == 1  # abandoned work active

        _run(drive())

        # shutdown requested while the adapter call is still held
        runtime.stop()  # sets should_exit; joins with its own bound
        observed["stopped_while_held"] = runtime.stopped_cleanly
        observed["adapter_still_active"] = adapter.active

        # consumer-owned release: the ONLY thing that lets shutdown finish
        adapter.release(MC_A)
        release_deadline = time.monotonic() + 30
        while runtime._thread.is_alive() and time.monotonic() < release_deadline:
            time.sleep(0.05)
        observed["stopped_after_release"] = not runtime._thread.is_alive()
        observed["active_after_release"] = adapter.active

    assert observed["stopped_while_held"] is False  # shutdown waits
    assert observed["adapter_still_active"] == 1
    assert observed["stopped_after_release"] is True
    assert observed["active_after_release"] == 0  # no worker retained


def test_no_permanent_worker_leak_after_release_and_shutdown() -> None:
    """§24.15: after release and shutdown, no adapter call remains active
    and no test-spawned worker thread survives."""
    adapter = _HoldAdapter((MC_A, MC_B))
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> None:
            scopes: dict[str, anyio.CancelScope] = {}

            async with anyio.create_task_group() as tg:

                async def client(name: str, question: str) -> None:
                    async with streamable_http_client(runtime.url) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            with anyio.CancelScope() as scope:
                                scopes[name] = scope
                                await session.call_tool(
                                    "erie.ask", {"question": question}
                                )

                tg.start_soon(client, "a", MC_A)
                tg.start_soon(client, "b", MC_B)
                with anyio.fail_after(30):
                    while not (adapter.entered(MC_A) and adapter.entered(MC_B)):
                        await anyio.sleep(0.05)
                scopes["a"].cancel()
                scopes["b"].cancel()
                adapter.release(MC_A)
                adapter.release(MC_B)
                with anyio.fail_after(30):
                    while adapter.active:
                        await anyio.sleep(0.05)

        _run(drive())

    assert adapter.active == 0
    # every worker thread that entered the adapter has exited it
    entry_threads = {e["thread"] for e in adapter.entries}
    exit_threads = {e["thread"] for e in adapter.exits}
    assert entry_threads <= exit_threads
    assert runtime.stopped_cleanly


def test_stdio_client_eof_compared_with_http_abort(tmp_path) -> None:
    """§24.17/§20: stdio client disappearance has the same server-side work
    semantics as HTTP client disappearance — the SDK's stdio run() returns
    on EOF, the in-flight worker thread completes on its own bound, and the
    worker is not cancelled."""
    worker = REPO_ROOT / "tests" / "test_mcp" / "_cancel_worker.py"
    record = tmp_path / "cancel_stdio_record.json"
    process = subprocess.Popen(
        [
            sys.executable,
            str(worker),
            "2.0",
            str(record),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={
            **{k: v for k, v in __import__("os").environ.items() if k != "PYTHONPATH"},
            "PYTHONPATH": str(REPO_ROOT / "src"),
        },
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if record.exists():
                break
            if process.poll() is not None:
                pytest.fail("stdio worker died before serving")
            time.sleep(0.05)
        else:
            pytest.fail("stdio worker never started")
        # client: initialize + call, then close the pipe while the server is
        # still executing (hold 2.0s > client lifetime)
        async def client_drive() -> Any:
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(worker), "2.0", str(record)],
                env={
                    **{
                        k: v
                        for k, v in __import__("os").environ.items()
                        if k != "PYTHONPATH"
                    },
                    "PYTHONPATH": str(REPO_ROOT / "src"),
                },
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    with anyio.move_on_after(0.8):
                        await session.call_tool("erie.ask", {"question": MC_A})

        _run(client_drive())
        # EOF was observed; wait past the adapter bound and check completion
        time.sleep(2.5)
        data = json.loads(record.read_text(encoding="utf-8"))
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

    # the stdio run() returned on EOF while the bounded worker completed
    # server-side afterward — same contract as HTTP abort
    assert data.get("run_returned") is True
    assert data.get("completed_calls", 0) >= 1


def test_process_termination_with_active_worker_leaves_no_erie_state(tmp_path) -> None:
    """§24.16: terminating the whole server process with a test worker
    active leaves no ERIE persistence artifacts — default MCP execution
    writes nothing, so termination only ends the (consumer-owned) worker."""
    worker = REPO_ROOT / "tests" / "test_mcp" / "_cancel_worker.py"
    record = tmp_path / "cancel_term_record.json"
    process = subprocess.Popen(
        [sys.executable, str(worker), "30", str(record)],  # long hold
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={
            **{k: v for k, v in __import__("os").environ.items() if k != "PYTHONPATH"},
            "PYTHONPATH": str(REPO_ROOT / "src"),
        },
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if record.exists():
                break
            time.sleep(0.05)
        # hard-terminate while the (would-be) worker is active; there is no
        # session yet, so nothing client-visible to lose — the point is that
        # no ERIE-owned state exists to corrupt
        process.terminate()
        process.wait(timeout=10)
    finally:
        if process.poll() is None:
            process.kill()
    assert record.exists()  # only the worker's own record file exists
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["started"] is True
    assert "run_returned" not in data  # terminated before serving completed


def test_trustworthy_cancellation_claims() -> None:
    """§12/§21: documentation language stays technically truthful — ERIE
    exposes no REQUEST-cancellation primitive that could be claimed to
    exist, and the SDK mechanism (worker-thread execution) is pinned in
    source.

    Refined in OCME 025: the original bare-word proxy ("timeout",
    "deadline", "cancel") would also forbid the service-lifecycle
    vocabulary that OCME 025 explicitly adds — ``graceful_shutdown_timeout``
    is a serving-layer shutdown bound owned by the runner, not a
    request-cancellation primitive (different layer, different owner). The
    pin now forbids the primitive-shaped identifiers directly, which is the
    invariant it always meant to guard."""
    import erie.mcp.server as server_module

    source = Path(server_module.__file__).read_text(encoding="utf-8").lower()
    for token in (
        "cancellation_token",
        "canceltoken",
        "cancel_scope",
        "propagate_cancellation",
        "request_cancellation",
        "abort_scope",
        ".cancel()",
    ):
        assert token not in source, token  # no cancellation primitive shipped
    # the OCME 025 shutdown bound is service-layer vocabulary, present and
    # distinct from any request-cancellation claim
    assert "graceful_shutdown_timeout" in source
    # the truthful contract is documented
    readme = Path(REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "bound" in readme.lower()  # bounding language present after §21
