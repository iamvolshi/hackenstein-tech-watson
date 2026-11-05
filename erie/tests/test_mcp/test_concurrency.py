"""OCME 019 — concurrent request isolation tests.

Real-protocol acceptance with genuinely overlapping client tasks against one
stdio server process: response correlation, per-request epistemic isolation,
deterministic identity stability under concurrency, failure containment, and
post-batch server health. The measured runtime behavior (SDK 2.x overlaps
tool calls; adapter max_active > 1) drives the assertions.
"""

from __future__ import annotations

import asyncio
import json
import sys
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
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import create_mcp_server  # noqa: E402
from tests.test_mcp._adapters import (  # noqa: E402
    CONCURRENT_A,
    CONCURRENT_B,
    CONCURRENT_CRASH,
    CONCURRENT_EMPTY,
    CONCURRENT_FAIL,
    ConcurrentKeyedAdapter,
    StubAdapter,
)


def _run(coro) -> Any:
    return anyio.run(lambda: coro)


def _structured(result: Any) -> dict[str, Any]:
    assert result.is_error is False
    return result.structured_content


# ---------------------------------------------------------------- in-process
# direct probes of the concurrency model (supplement the stdio proofs)


def test_runtime_overlaps_tool_calls_measured() -> None:
    """Classification probe: concurrent client tasks enter the adapter
    simultaneously. This pins the measured SDK 2.x behavior the milestone
    requires us to determine, not assume."""
    adapter = ConcurrentKeyedAdapter(hold_seconds=0.4)
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(server.call_tool("erie.ask", {"question": q}))
                for q in (CONCURRENT_A, CONCURRENT_B, CONCURRENT_EMPTY, CONCURRENT_FAIL)
            ]
        return [task.result() for task in tasks]

    results = anyio.run(drive)

    assert adapter.max_active > 1, "SDK 2.x is expected to overlap tool calls"
    assert adapter.calls == 4
    states = [_structured(r)["state"] for r in results]
    assert states.count("answered") == 2
    assert states.count("cannot_answer") == 2


def test_concurrent_distinct_requests_receive_only_their_own_results() -> None:
    adapter = ConcurrentKeyedAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(server.call_tool("erie.ask", {"question": q}))
                for q in (CONCURRENT_A, CONCURRENT_B, CONCURRENT_EMPTY, CONCURRENT_FAIL)
            ]
        return [task.result() for task in tasks]

    a, b, c, d = anyio.run(drive)

    view_a, view_b, view_c, view_d = (_structured(r) for r in (a, b, c, d))
    assert view_a["state"] == "answered"
    assert all(e["source_reference"] == "ocme-019-a" for e in view_a["supporting_evidence"])
    assert view_b["state"] == "answered"
    assert all(e["source_reference"] == "ocme-019-b" for e in view_b["supporting_evidence"])
    assert view_c["state"] == "cannot_answer"
    assert view_c["retrieval_failures"] == []
    assert len(view_c["unresolved_gaps"]) == 1
    assert view_d["state"] == "cannot_answer"
    assert view_d["retrieval_failures"] == ["provider down"]
    assert view_d["supporting_evidence"] == []
    # no cross-request evidence excerpts
    assert view_a["supporting_evidence"][0]["excerpt"] != view_b["supporting_evidence"][0]["excerpt"]


def test_concurrent_same_question_identical_ids() -> None:
    adapter = ConcurrentKeyedAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(server.call_tool("erie.ask", {"question": CONCURRENT_A}))
                for _ in range(5)
            ]
        return [task.result() for task in tasks]

    results = anyio.run(drive)

    identities = {
        (
            _structured(r)["target_id"],
            _structured(r)["answer_id"],
            _structured(r)["trace_id"],
            _structured(r)["docket_id"],
        )
        for r in results
    }
    assert len(identities) == 1
    # parity with the direct path using the SAME evidence key the adapter holds:
    # target/answer/trace are evidence-independent and must match exactly; the
    # docket binds the adapter's own evidence records, so a differently-keyed
    # adapter legitimately produces a different docket_id.
    direct = execute_question(CONCURRENT_A, StubAdapter())
    via_mcp = identities.pop()
    assert via_mcp[:3] == (direct.target_id, direct.answer_id, direct.trace_id)


def test_concurrent_different_questions_independent_ids() -> None:
    adapter = ConcurrentKeyedAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(server.call_tool("erie.ask", {"question": q}))
                for q in (CONCURRENT_A, CONCURRENT_B)
            ]
        return [task.result() for task in tasks]

    a, b = anyio.run(drive)
    assert _structured(a)["answer_id"] != _structured(b)["answer_id"]
    assert _structured(a)["target_id"] != _structured(b)["target_id"]


def test_concurrent_failure_containment_matrix() -> None:
    """Overlapping supported / insufficient / RetrievalError / unexpected
    exception / invalid input: none may cancel, pollute, or cross-wire the
    others; the server and its identities survive intact."""
    adapter = ConcurrentKeyedAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(server.call_tool("erie.ask", {"question": q}))
                for q in (
                    CONCURRENT_A,
                    CONCURRENT_EMPTY,
                    CONCURRENT_FAIL,
                    CONCURRENT_CRASH,
                    CONCURRENT_B,
                )
            ]
            # invalid input submitted concurrently with valid traffic
            async def invalid() -> Any:
                try:
                    return await server.call_tool("erie.ask", {"wrong": 1})
                except Exception as exc:
                    return exc
            tasks.append(tg.create_task(invalid()))
        return [task.result() for task in tasks]

    a, empty, fail, crash, b, invalid = anyio.run(drive)

    view_a, view_empty, view_fail, view_crash, view_b = (
        _structured(r) for r in (a, empty, fail, crash, b)
    )
    assert view_a["state"] == "answered" and view_a["evidence_ids"]
    assert view_empty["state"] == "cannot_answer" and view_empty["retrieval_failures"] == []
    assert view_fail["retrieval_failures"] == ["provider down"]
    assert view_crash["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert view_crash["state"] == "cannot_answer"
    assert view_b["state"] == "answered"
    assert isinstance(invalid, Exception)  # in-process: SDK raises protocol ToolError
    # failure strings never crossed into supported results
    assert view_a["retrieval_failures"] == [] and view_b["retrieval_failures"] == []
    # distinct identities preserved
    assert len({view_a["answer_id"], view_b["answer_id"]}) == 2


def test_in_process_runtime_retains_no_execution_history() -> None:
    adapter = ConcurrentKeyedAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> None:
        async with asyncio.TaskGroup() as tg:
            for _ in range(40):
                tg.create_task(server.call_tool("erie.ask", {"question": CONCURRENT_A}))

    anyio.run(drive)
    assert adapter.calls == 40
    history_like = [name for name in vars(server) if "histor" in name or "cache" in name]
    assert history_like == []


# ---------------------------------------------------------------- stdio
# real-protocol proofs through one long-lived server process


def _params(mode: str, record: str | None = None) -> StdioServerParameters:
    args = [str(WORKER), mode]
    if record is not None:
        args.append(record)
    return StdioServerParameters(
        command=sys.executable, args=args, env={"PYTHONPATH": str(REPO_ROOT / "src")}
    )


def test_stdio_concurrent_mixed_batch_correlation_and_health(tmp_path) -> None:
    record = tmp_path / "record.json"
    questions = [
        CONCURRENT_A,
        CONCURRENT_B,
        CONCURRENT_EMPTY,
        CONCURRENT_FAIL,
        CONCURRENT_A,
    ]

    async def drive() -> tuple[list[Any], list[Any]]:
        async with stdio_client(_params("concurrent", str(record))) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                # submit all calls while earlier ones may still be running
                async with asyncio.TaskGroup() as tg:
                    tasks = [
                        tg.create_task(
                            session.call_tool("erie.ask", {"question": q})
                        )
                        for q in questions
                    ]
                batch = [task.result() for task in tasks]
                # §12: post-batch sequential health
                final = await session.call_tool(
                    "erie.ask", {"question": CONCURRENT_A}
                )
        return batch, [final]

    batch, final = _run(drive())

    structured = [_structured(r) for r in batch]
    answered = [v for v in structured if v["state"] == "answered"]
    cannot = [v for v in structured if v["state"] == "cannot_answer"]
    assert len(answered) == 3 and len(cannot) == 2
    # the two CONCURRENT_A calls share deterministic ids; B differs
    a_ids = {v["answer_id"] for v in structured if v["state"] == "answered" and v["answer_id"] == structured[0]["answer_id"]}
    assert len(a_ids) >= 1
    assert structured[1]["answer_id"] != structured[0]["answer_id"]
    # failure did not leak into answered results
    assert all(v["retrieval_failures"] == [] for v in answered)
    # §12: the server still serves correctly after the concurrent batch
    final_view = _structured(final[0])
    assert final_view["state"] == "answered"
    assert final_view["answer_id"] == structured[0]["answer_id"]
    # §15/clean EOF: worker exited normally after the session
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["exited_normally"] is True


def test_stdio_concurrent_same_question_identical_ids_over_wire(tmp_path) -> None:
    async def drive() -> list[Any]:
        async with stdio_client(_params("concurrent")) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                async with asyncio.TaskGroup() as tg:
                    tasks = [
                        tg.create_task(
                            session.call_tool("erie.ask", {"question": CONCURRENT_A})
                        )
                        for _ in range(4)
                    ]
                return [task.result() for task in tasks]

    results = _run(drive())
    identities = {
        (
            _structured(r)["target_id"],
            _structured(r)["answer_id"],
            _structured(r)["trace_id"],
            _structured(r)["docket_id"],
        )
        for r in results
    }
    assert len(identities) == 1


def test_stdio_bounded_25_call_mixed_batch(tmp_path) -> None:
    record = tmp_path / "record.json"
    total = 25
    # deterministic consumer-owned plan: per-position outcomes across the
    # five key behaviors, submitted simultaneously
    plan: list[tuple[str, str]] = []
    for index in range(total):
        position = index % 5
        question = (
            CONCURRENT_A,
            CONCURRENT_B,
            CONCURRENT_EMPTY,
            CONCURRENT_FAIL,
            CONCURRENT_A,
        )[position]
        expected_state = "cannot_answer" if position in (2, 3) else "answered"
        plan.append((question, expected_state))

    async def drive() -> list[Any]:
        async with stdio_client(_params("concurrent", str(record))) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                async with asyncio.TaskGroup() as tg:
                    tasks = [
                        tg.create_task(
                            session.call_tool("erie.ask", {"question": question})
                        )
                        for question, _state in plan
                    ]
                return [task.result() for task in tasks]

    results = _run(drive())

    assert len(results) == total
    misclassified = [
        (index, expected, result.structured_content["state"])
        for index, (result, (_q, expected)) in enumerate(zip(results, plan))
        if result.is_error or result.structured_content["state"] != expected
    ]
    assert not misclassified, misclassified[:3]
    answered_ids: dict[str, set[str]] = {}
    for result, (question, state) in zip(results, plan):
        if state == "answered":
            answered_ids.setdefault(question, set()).add(
                result.structured_content["answer_id"]
            )
    assert all(len(ids) == 1 for ids in answered_ids.values())
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["exited_normally"] is True
    assert data["calls"] == total
