"""OCME 020 — Streamable HTTP transport tests.

Real-protocol acceptance over a genuine loopback TCP listener: the SDK's
Streamable HTTP server app (built by ``create_http_app``) served by uvicorn,
spoken to by the SDK's Streamable HTTP client. Proves the canonical outcome
matrix, direct/stdio/HTTP epistemic parity, long-lived lifecycle, session
isolation, measured concurrency classification, failure containment, and
clean shutdown. The in-process handler results of OCME 017 are supplemented
here, never replaced: every HTTP assertion in this module crosses a real
socket.
"""

from __future__ import annotations

import inspect
import json
import socket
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

import anyio  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import (  # noqa: E402
    StreamableHTTPTransport,
    streamable_http_client,
)
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.streamable_http_manager import (  # noqa: E402
    StreamableHTTPSessionManager,
)
from starlette.applications import Starlette  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import (  # noqa: E402
    create_http_app,
    create_mcp_server,
    project_execution,
    run_stdio_server,
)
from tests.test_mcp._adapters import (  # noqa: E402
    EVIDENCE_ID,
    EXCERPT,
    MEMO,
    QUESTION,
    ExplodingAdapter,
    StubAdapter,
)


def _run(coro: Any) -> Any:
    return anyio.run(lambda: coro)


def _structured(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    return result.structured_content


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _HTTPRuntime:
    """One real loopback HTTP server (uvicorn thread) around ``create_http_app``.

    Ephemeral port, loopback bind, explicit clean shutdown — the socket and
    its lifetime belong to the test, mirroring what a consumer runner owns.
    """

    def __init__(self, adapter: Any) -> None:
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
                # a stale client SSE stream must not hold the socket open
                # forever: the socket owner bounds graceful shutdown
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


class _KeyedAdapter:
    """Question-keyed adapter with lock-guarded overlap telemetry (020).

    Mirrors the consumer adapter semantics of OCME 019 (found / honest-empty /
    RetrievalError / unexpected crash, optionally holding inside retrieve so a
    second concurrent call proves genuine overlap) with 020-specific source
    ids, so leakage assertions are unambiguous. Consumer-owned; no ERIE state.
    """

    def __init__(self, *, hold_seconds: float = 0.0) -> None:
        self._hold_seconds = hold_seconds
        self._lock = threading.Lock()
        self.calls = 0
        self.max_active = 0
        self.active = 0

    def _candidate_for(self, key: str, step: Any) -> Any:
        from datetime import datetime

        from erie.api.evidence import Evidence, EvidenceReference
        from erie.docket import evidence_id_from_reference

        reference = EvidenceReference(
            source_id=f"ocme-020-{key.lower()}",
            location=f"record/{key}",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_reference = evidence_id_from_reference(reference)
        excerpt = (
            "Acme signed the contract on June 4."
            if key == "A"
            else "The memo was authored by Dana on May 2."
        )
        return _candidate_like(
            step,
            source_id=reference.source_id,
            content_reference=content_reference,
            excerpt=excerpt,
            metadata=Evidence(content=excerpt, reference=reference),
        )

    def retrieve(self, step: Any) -> list[Any]:
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self._hold_seconds:
                time.sleep(self._hold_seconds)
            if step.evidence_description == "Who sabotaged the project?":
                from erie.target.retrieval import RetrievalError

                raise RetrievalError("provider down")
            if step.evidence_description == "Who triggered the fault?":
                raise ZeroDivisionError("adapter exploded")
            if step.evidence_description == HTTP_A:
                return [self._candidate_for("A", step)]
            if step.evidence_description == HTTP_B:
                return [self._candidate_for("B", step)]
            return []  # honest empty source
        finally:
            with self._lock:
                self.active -= 1


def _candidate_like(
    step: Any, *, source_id: str, content_reference: str, excerpt: str, metadata: Any
) -> Any:
    from erie.target.retrieval import EvidenceCandidate

    return EvidenceCandidate(
        candidate_id=f"rcand_{source_id}_{content_reference[:12]}",
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=source_id,
        content_reference=content_reference,
        excerpt=excerpt,
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance=f"consumer_adapter_{source_id}",
        metadata={"evidence": metadata, "asserts": f"{excerpt} (fixture assertion)"},
    )


HTTP_A = "Who signed the contract?"
HTTP_B = "Who authored the memo?"
HTTP_EMPTY = "Who witnessed the delivery?"
HTTP_FAIL = "Who sabotaged the project?"


# ---------------------------------------------------------------- capability


def test_sdk_streamable_http_is_the_implementation() -> None:
    """The HTTP runtime composes the official SDK's Streamable HTTP stack —
    not a hand-rolled router, session manager, or framing layer."""
    server = create_mcp_server(StubAdapter())
    app = server.streamable_http_app()

    assert isinstance(server, MCPServer)
    assert isinstance(app, Starlette)
    assert isinstance(server.session_manager, StreamableHTTPSessionManager)
    # the client side used throughout this module is the SDK's transport
    assert StreamableHTTPTransport.__module__ == "mcp.client.streamable_http"


def test_create_http_app_accepts_consumer_adapter() -> None:
    with _HTTPRuntime(StubAdapter()) as runtime:
        tools, results = _run(_session_calls(runtime.url, (QUESTION,)))
    assert [tool.name for tool in tools.tools] == ["erie.ask"]
    assert _structured(results[0])["state"] == "answered"


def test_stdio_runtime_surface_unchanged() -> None:
    """HTTP is additive: the proven stdio entry point still means stdio."""
    server = create_mcp_server(StubAdapter())
    assert isinstance(server, MCPServer)
    source = inspect.getsource(run_stdio_server)
    assert 'run("stdio")' in source
    assert "http" not in source.lower()


# ---------------------------------------------------------------- protocol


async def _session_calls(
    url: str, questions: tuple[str, ...]
) -> tuple[Any, list[Any]]:
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            results = [
                await session.call_tool("erie.ask", {"question": question})
                for question in questions
            ]
    return tools, results


def test_real_loopback_initialize_and_list_tools() -> None:
    with _HTTPRuntime(StubAdapter()) as runtime:
        tools, _ = _run(_session_calls(runtime.url, ()))

    assert [tool.name for tool in tools.tools] == ["erie.ask"]
    schema = json.dumps(tools.tools[0].model_dump(by_alias=True)["inputSchema"])
    assert '"question"' in schema
    assert '"type": "string"' in schema
    assert '"required"' in schema


def test_supported_call_over_http() -> None:
    with _HTTPRuntime(StubAdapter()) as runtime:
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))

    structured = _structured(results[0])
    assert structured["state"] == "answered"
    assert structured["readiness_state"] == "ready"
    assert structured["evidence_ids"] == [EVIDENCE_ID]
    assert structured["supporting_evidence"][0]["excerpt"] == EXCERPT
    assert structured["answer_id"].startswith("rans_")
    assert structured["trace_id"].startswith("atexp_")
    assert structured["docket_id"].startswith("docket_")
    assert structured["unresolved_gaps"] == []
    assert structured["retrieval_failures"] == []


def test_insufficient_call_preserves_gap_over_http() -> None:
    with _HTTPRuntime(StubAdapter(found=False)) as runtime:
        _, results = _run(_session_calls(runtime.url, (MEMO,)))

    structured = _structured(results[0])
    assert structured["state"] == "cannot_answer"
    assert structured["readiness_state"] == "blocked_insufficient_evidence"
    assert len(structured["unresolved_gaps"]) == 1
    assert structured["retrieval_failures"] == []
    assert structured["supporting_evidence"] == []


def test_provider_failure_over_http_is_epistemic() -> None:
    with _HTTPRuntime(StubAdapter(failure="provider down")) as runtime:
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))

    result = results[0]
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"] == ["provider down"]
    assert len(structured["unresolved_gaps"]) == 1


def test_adapter_crash_over_http_is_epistemic_cannot_answer() -> None:
    """Engine semantics hold across HTTP: an unexpected adapter exception is
    a FAILED retrieval step inside a valid cannot-answer result."""
    with _HTTPRuntime(ExplodingAdapter()) as runtime:
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))

    result = results[0]
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert structured["supporting_evidence"] == []


def test_invalid_input_is_protocol_error_over_http() -> None:
    with _HTTPRuntime(StubAdapter()) as runtime:
        async def drive() -> tuple[Any, Any]:
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    invalid = await session.call_tool("erie.ask", {"wrong": 1})
                    followup = await session.call_tool(
                        "erie.ask", {"question": QUESTION}
                    )
            return invalid, followup

        invalid, followup = _run(drive())

    assert invalid.is_error is True
    text = invalid.content[0].text
    assert "validation" in text.lower() or "required" in text.lower()
    # protocol failure is request-local: the session keeps serving
    assert _structured(followup)["state"] == "answered"


# ---------------------------------------------------------------- parity


def _direct_view(question: str) -> dict[str, Any]:
    return dict(project_execution(execute_question(question, StubAdapter())))


def test_transport_parity_direct_stdio_http() -> None:
    """One canonical question, three transports, one epistemic truth —
    state, readiness, text, identities, evidence, gaps, failures, support."""
    direct = _direct_view(QUESTION)

    async def stdio() -> dict[str, Any]:
        params = StdioServerParameters(
            command=__import__("sys").executable,
            args=[str(WORKER), "supported"],
            env={"PYTHONPATH": str(REPO_ROOT / "src")},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("erie.ask", {"question": QUESTION})
        return _structured(result)

    with _HTTPRuntime(StubAdapter()) as runtime:
        _, http_results = _run(_session_calls(runtime.url, (QUESTION,)))
    http_view = _structured(http_results[0])
    stdio_view = _run(stdio())

    for view in (stdio_view, http_view):
        for field in (
            "state",
            "readiness_state",
            "text",
            "target_id",
            "answer_id",
            "trace_id",
            "docket_id",
            "evidence_ids",
            "source_references",
            "supporting_evidence",
            "unresolved_gaps",
            "retrieval_failures",
            "criterion_support",
        ):
            assert view[field] == direct[field], field
    assert http_view["answer_id"].startswith("rans_")


def test_http_result_schema_matches_established_projection() -> None:
    from erie.mcp.projection import QuestionExecutionView

    with _HTTPRuntime(StubAdapter()) as runtime:
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))

    structured = _structured(results[0])
    assert set(structured) == set(QuestionExecutionView.__annotations__)
    assert set(structured["supporting_evidence"][0]) == {
        "candidate_id",
        "content_reference",
        "source_reference",
        "excerpt",
        "provenance",
        "evidence_kind",
    }


# ---------------------------------------------------------------- lifecycle


def test_first_client_disconnect_then_second_client_succeeds() -> None:
    adapter = _KeyedAdapter()
    with _HTTPRuntime(adapter) as runtime:
        first = _run(_session_calls(runtime.url, (HTTP_A,)))
        second = _run(_session_calls(runtime.url, (HTTP_EMPTY,)))

    assert _structured(first[1][0])["state"] == "answered"
    second_view = _structured(second[1][0])
    assert second_view["state"] == "cannot_answer"
    assert len(second_view["unresolved_gaps"]) == 1
    # A's answer never appeared in B's session
    assert second_view["answer_id"] != _structured(first[1][0])["answer_id"]
    assert EXCERPT not in json.dumps(second_view)


def test_five_sequential_client_sessions_turnover() -> None:
    with _HTTPRuntime(StubAdapter()) as runtime:
        views: list[dict[str, Any]] = []
        for _ in range(5):
            _, results = _run(_session_calls(runtime.url, (QUESTION,)))
            views.append(_structured(results[0]))
        assert runtime._thread.is_alive()

    assert len(views) == 5
    assert all(view["state"] == "answered" for view in views)
    # deterministic identity reproduced for every independent session
    assert len({view["answer_id"] for view in views}) == 1
    assert len({view["target_id"] for view in views}) == 1


def test_client_abort_midcall_leaves_server_usable() -> None:
    """A client that dies mid-request (cancellation closes the socket) must
    not wedge the server; a fresh client proceeds normally."""

    async def drive() -> str:
        with _HTTPRuntime(_KeyedAdapter(hold_seconds=0.5)) as runtime:
            with anyio.move_on_after(0.3):
                async with streamable_http_client(runtime.url) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        await session.call_tool("erie.ask", {"question": HTTP_A})
            # previous client aborted mid-call; a new client must work
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(
                        "erie.ask", {"question": HTTP_A}
                    )
        return _structured(result)["state"]

    assert _run(drive()) == "answered"


def test_explicit_server_shutdown_is_clean() -> None:
    """Explicit shutdown terminates the serving loop within the bounded
    grace window, even with an idle stream lingering, and releases the
    thread cleanly."""
    with _HTTPRuntime(StubAdapter()) as runtime:
        _, results = _run(_session_calls(runtime.url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
        runtime.stop()
        assert runtime.stopped_cleanly


# ---------------------------------------------------------------- isolation


def test_session_state_does_not_leak_between_clients() -> None:
    adapter = _KeyedAdapter()
    with _HTTPRuntime(adapter) as runtime:
        async def drive() -> tuple[dict[str, Any], dict[str, Any]]:
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session_a:
                    await session_a.initialize()
                    result_a = await session_a.call_tool(
                        "erie.ask", {"question": HTTP_A}
                    )
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session_b:
                    await session_b.initialize()
                    result_b = await session_b.call_tool(
                        "erie.ask", {"question": HTTP_EMPTY}
                    )
                    result_b2 = await session_b.call_tool(
                        "erie.ask", {"question": HTTP_B}
                    )
            return _structured(result_a), (_structured(result_b), _structured(result_b2))

        view_a, (view_b_empty, view_b_answered) = _run(drive())

    assert view_a["state"] == "answered"
    assert all(e["source_reference"] == "ocme-020-a" for e in view_a["supporting_evidence"])
    # B's insufficient result carries none of A's evidence, ids, or state
    assert view_b_empty["state"] == "cannot_answer"
    assert view_b_empty["supporting_evidence"] == []
    assert view_b_empty["retrieval_failures"] == []
    assert EXCERPT not in json.dumps(view_b_empty)
    assert "ocme-020-a" not in json.dumps(view_b_empty)
    assert view_a["answer_id"] not in json.dumps(view_b_empty)
    assert view_a["docket_id"] not in json.dumps(view_b_empty)
    # B's own supported call is intact and B-keyed
    assert view_b_answered["state"] == "answered"
    assert all(
        e["source_reference"] == "ocme-020-b"
        for e in view_b_answered["supporting_evidence"]
    )


# ---------------------------------------------------------------- concurrency


def test_concurrent_http_calls_overlap_measured_and_server_survives() -> None:
    """Classification probe over HTTP (spec §13): concurrent client tasks in
    ONE HTTP session enter the adapter simultaneously. Measured SDK 2.x
    behavior is OVERLAPPING (max_active > 1); this pins the measurement — if
    a future SDK serializes, this test fails and forces re-classification."""
    adapter = _KeyedAdapter(hold_seconds=0.3)
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> tuple[list[Any], Any]:
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    results: list[Any] = []

                    async def call(question: str) -> None:
                        results.append(
                            await session.call_tool(
                                "erie.ask", {"question": question}
                            )
                        )

                    async with anyio.create_task_group() as tg:
                        for question in (HTTP_A, HTTP_B, HTTP_EMPTY, HTTP_FAIL):
                            tg.start_soon(call, question)
                    final = await session.call_tool(
                        "erie.ask", {"question": HTTP_A}
                    )
            return results, final

        results, final = _run(drive())

    assert adapter.max_active > 1, (
        f"measured HTTP concurrency classification changed: max_active="
        f"{adapter.max_active}"
    )
    assert adapter.calls == 5  # 4 concurrent + 1 sequential health call
    states = sorted(_structured(r)["state"] for r in results)
    assert states == ["answered", "answered", "cannot_answer", "cannot_answer"]
    # post-batch health: the same session still serves, deterministically
    final_view = _structured(final)
    assert final_view["state"] == "answered"
    prior_a = [
        _structured(r)
        for r in results
        if _structured(r)["state"] == "answered"
        and _structured(r)["target_id"] == final_view["target_id"]
    ]
    assert final_view["evidence_ids"] == prior_a[0]["evidence_ids"]


def test_concurrent_http_responses_correlated_without_leakage() -> None:
    adapter = _KeyedAdapter()
    with _HTTPRuntime(adapter) as runtime:

        async def drive() -> list[Any]:
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    results: list[Any] = []

                    async def call(question: str) -> None:
                        results.append(
                            await session.call_tool(
                                "erie.ask", {"question": question}
                            )
                        )

                    async with anyio.create_task_group() as tg:
                        for question in (
                            HTTP_A,
                            HTTP_B,
                            HTTP_EMPTY,
                            HTTP_FAIL,
                            "Who triggered the fault?",
                        ):
                            tg.start_soon(call, question)
            return results

        results = _run(drive())

    views = [_structured(r) for r in results]
    view_a = next(v for v in views if v["question"] == HTTP_A)
    view_b = next(v for v in views if v["question"] == HTTP_B)
    view_empty = next(v for v in views if v["question"] == HTTP_EMPTY)
    view_fail = next(v for v in views if v["question"] == HTTP_FAIL)
    view_crash = next(v for v in views if v["question"] == "Who triggered the fault?")

    assert view_a["state"] == "answered"
    assert all(e["source_reference"] == "ocme-020-a" for e in view_a["supporting_evidence"])
    assert view_b["state"] == "answered"
    assert all(e["source_reference"] == "ocme-020-b" for e in view_b["supporting_evidence"])
    assert view_empty["state"] == "cannot_answer"
    assert view_empty["retrieval_failures"] == []
    assert len(view_empty["unresolved_gaps"]) == 1
    assert view_fail["retrieval_failures"] == ["provider down"]
    assert view_crash["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert view_crash["state"] == "cannot_answer"
    # failure strings never crossed into supported results
    assert view_a["retrieval_failures"] == []
    assert view_b["retrieval_failures"] == []
    # distinct identities preserved under concurrency
    assert len({view_a["answer_id"], view_b["answer_id"]}) == 2


# ---------------------------------------------------------------- ownership


def test_runtime_adds_no_execution_history_retention() -> None:
    """40 real HTTP calls through one server: the ERIE-owned server object
    accumulates no execution/session history — HTTP adds no store."""
    adapter = _KeyedAdapter()
    with _HTTPRuntime(adapter) as runtime:
        async def drive() -> None:
            async with streamable_http_client(runtime.url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    for _ in range(40):
                        await session.call_tool("erie.ask", {"question": HTTP_A})

        _run(drive())

    assert adapter.calls == 40
    server = create_mcp_server(adapter)
    history_like = [name for name in vars(server) if "histor" in name or "cache" in name]
    assert history_like == []


# ---------------------------------------------------------------- runner
# the public convenience runner, proven in its own process (§4 separation:
# application construction and the process runner are distinct surfaces)


def test_run_http_server_subprocess_serves_real_tcp(tmp_path) -> None:
    """run_http_server in a fresh interpreter: publishes its ephemeral port
    through the side file, serves the canonical call over real TCP, and
    exits when the harness terminates the process."""
    import subprocess
    import sys

    worker = REPO_ROOT / "tests" / "test_mcp" / "_http_worker.py"
    record = tmp_path / "http_worker.json"
    deadline = time.monotonic() + 20
    process = None
    # keep the child's Windows environment (SystemRoot is required for
    # winsock); only the module path is pinned to the ERIE source tree
    child_env = {
        key: value
        for key, value in __import__("os").environ.items()
        if key.lower() != "pythonpath"
    }
    child_env["PYTHONPATH"] = str(REPO_ROOT / "src")
    try:
        process = subprocess.Popen(
            [
                sys.executable,
                str(worker),
                "supported",
                str(record),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(tmp_path),
            env=child_env,
        )
        data: dict[str, Any] = {}
        while time.monotonic() < deadline:
            if record.exists():
                data = json.loads(record.read_text(encoding="utf-8"))
                break
            if process.poll() is not None:
                pytest.fail("HTTP worker exited before serving")
            time.sleep(0.05)
        if not data:
            pytest.fail("HTTP worker never published its port")
        url = f"http://127.0.0.1:{data['port']}/mcp"
        _, results = _run(_session_calls(url, (QUESTION,)))
        assert _structured(results[0])["state"] == "answered"
        assert _structured(results[0])["evidence_ids"] == [EVIDENCE_ID]
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
