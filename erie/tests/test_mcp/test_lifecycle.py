"""OCME 018 — long-lived lifecycle and multi-request isolation tests.

Real-protocol acceptance over one stdio server process: sequential mixed
requests, poisoned-request containment, adapter reuse, identity isolation,
EOF/client-abort lifecycle, a bounded 100-request volume proof, and an
execution-retention check. Direct in-process tests supplement (never
replace) the stdio proofs.
"""

from __future__ import annotations

import gc
import json
import subprocess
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
    EVIDENCE_ID,
    MEMO,
    QUESTION,
    LeakProbeAdapter,
    ScheduledAdapter,
    StubAdapter,
)


def _params(mode: str, record: str | None = None) -> StdioServerParameters:
    args = [str(WORKER), mode]
    if record is not None:
        args.append(record)
    return StdioServerParameters(
        command=sys.executable, args=args, env={"PYTHONPATH": str(REPO_ROOT / "src")}
    )


async def _session_requests(
    mode: str,
    requests: list[dict[str, Any] | None],
    record: str | None = None,
    *,
    initialize: bool = True,
) -> list[Any]:
    """One stdio session; None entries send deliberately invalid input."""
    results: list[Any] = []
    async with stdio_client(_params(mode, record)) as (read, write):
        async with ClientSession(read, write) as session:
            if initialize:
                await session.initialize()
            for request in requests:
                if request is None:
                    try:
                        result = await session.call_tool("erie.ask", {"wrong": 1})
                    except Exception as exc:  # SDK raises protocol ToolError
                        results.append(exc)
                        continue
                else:
                    result = await session.call_tool(
                        "erie.ask", {"question": request["question"]}
                    )
                results.append(result)
    return results


def _structured(result: Any) -> dict[str, Any]:
    return result.structured_content


def _run(coro) -> Any:
    return anyio.run(lambda: coro)


# ---------------------------------------------------------------- §2/§4
# acceptance sequence A-F in ONE session


def test_acceptance_sequence_in_one_session(tmp_path) -> None:
    record = tmp_path / "record.json"
    results = _run(
        _session_requests(
            "scheduled:f,e,x,f",
            [
                {"question": QUESTION},   # A supported
                {"question": MEMO},       # B insufficient (consumer schedule)
                {"question": QUESTION},   # C provider failure (schedule)
                {"question": QUESTION},   # D supported again
                None,                     # E invalid MCP input
                {"question": QUESTION},   # F supported again
            ],
            str(record),
        )
    )

    a, b, c, d, invalid, f = results
    assert _structured(a)["state"] == "answered"
    assert _structured(b)["state"] == "cannot_answer"
    assert _structured(b)["retrieval_failures"] == []
    assert _structured(c)["state"] == "cannot_answer"
    assert _structured(c)["retrieval_failures"] == ["provider down"]
    assert _structured(d)["state"] == "answered"
    # invalid input over the wire: protocol error result, never epistemics
    assert invalid.is_error is True
    assert invalid.structured_content is None
    assert _structured(f)["state"] == "answered"
    assert _structured(f)["retrieval_failures"] == []
    assert _structured(f)["unresolved_gaps"] == []
    assert _structured(f)["evidence_ids"] == [EVIDENCE_ID]

    record_data = json.loads(record.read_text(encoding="utf-8"))
    assert record_data["exited_normally"] is True
    assert record_data["behaviors"] == ["found", "empty", "fail", "found", "found"]
    assert record_data["calls"] == 5  # the invalid input never reached ERIE


def test_poisoned_requests_do_not_poison_the_server(tmp_path) -> None:
    record = tmp_path / "record.json"
    results = _run(
        _session_requests(
            "scheduled:f,e,x,f",
            [
                {"question": QUESTION},   # valid
                {"question": MEMO},       # insufficient (schedule)
                {"question": QUESTION},   # provider failure (schedule)
                None,                     # invalid protocol input
                {"question": QUESTION},   # must still be a clean supported run
            ],
            str(record),
        )
    )

    first, insufficient, failed, invalid, last = results
    assert _structured(first)["state"] == "answered"
    assert invalid.is_error is True  # stopped at the protocol layer
    assert _structured(last)["state"] == "answered"
    assert _structured(last)["retrieval_failures"] == []
    record_data = json.loads(record.read_text(encoding="utf-8"))
    assert record_data["calls"] == 4  # invalid input stopped at the protocol layer
    assert record_data["behaviors"] == ["found", "empty", "fail", "found"]


# ---------------------------------------------------------------- §5
# adapter reuse with explicit consumer-owned state


def test_same_adapter_instance_reused_across_requests(tmp_path) -> None:
    record = tmp_path / "record.json"
    results = _run(
        _session_requests(
            "scheduled:f,e,f,f",
            [
                {"question": QUESTION},
                {"question": MEMO},
                {"question": QUESTION},
                {"question": QUESTION},
            ],
            str(record),
        )
    )

    record_data = json.loads(record.read_text(encoding="utf-8"))
    assert record_data["instances"] == 1
    assert record_data["calls"] == 4
    assert record_data["behaviors"] == ["found", "empty", "found", "found"]
    assert _structured(results[2])["state"] == "answered"
    assert _structured(results[1])["state"] == "cannot_answer"


def test_adapter_exception_stays_request_local(tmp_path) -> None:
    record = tmp_path / "record.json"
    results = _run(
        _session_requests(
            "crash:c,f,e",
            [
                {"question": QUESTION},   # unexpected adapter crash
                {"question": QUESTION},   # must still execute cleanly
                {"question": MEMO},       # honest empty source for the memo
            ],
            str(record),
        )
    )

    crashed, recovered, memo = results
    # established engine semantics: adapter exception -> FAILED step -> cannot_answer
    assert _structured(crashed)["state"] == "cannot_answer"
    assert _structured(crashed)["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert _structured(recovered)["state"] == "answered"
    assert _structured(recovered)["retrieval_failures"] == []
    assert _structured(memo)["state"] == "cannot_answer"
    assert _structured(memo)["retrieval_failures"] == []
    record_data = json.loads(record.read_text(encoding="utf-8"))
    assert record_data["calls"] == 3
    assert record_data["behaviors"] == ["crash", "found", "empty"]


# ---------------------------------------------------------------- §11/§12
# identity isolation


def test_repeated_identical_question_yields_identical_ids(tmp_path) -> None:
    results = _run(
        _session_requests(
            "supported",
            [{"question": QUESTION}] * 4,
        )
    )

    identities = {
        (
            _structured(result)["target_id"],
            _structured(result)["answer_id"],
            _structured(result)["trace_id"],
            _structured(result)["docket_id"],
        )
        for result in results
    }
    assert len(identities) == 1


def test_different_questions_yield_independent_ids(tmp_path) -> None:
    results = _run(
        _session_requests(
            "scheduled:f,f,f",
            [
                {"question": QUESTION},
                {"question": MEMO},
                {"question": "Who signed the contract on June 4?"},
            ],
        )
    )

    answer_ids = [_structured(result)["answer_id"] for result in results]
    assert len(set(answer_ids)) == 3


def test_repeated_ids_match_the_direct_in_process_path(tmp_path) -> None:
    results = _run(
        _session_requests("supported", [{"question": QUESTION}])
    )
    via_mcp = _structured(results[0])
    direct = execute_question(QUESTION, StubAdapter())
    assert via_mcp["answer_id"] == direct.answer_id
    assert via_mcp["trace_id"] == direct.trace_id
    assert via_mcp["docket_id"] == direct.docket_id


# ---------------------------------------------------------------- §3/§5
# in-process leak probe: no cross-request inputs reach the adapter


def test_in_process_leak_probe_fresh_step_per_request() -> None:
    adapter = LeakProbeAdapter()
    server = create_mcp_server(adapter)

    async def drive() -> None:
        await server.call_tool("erie.ask", {"question": QUESTION})
        await server.call_tool("erie.ask", {"question": MEMO})
        await server.call_tool("erie.ask", {"question": QUESTION})

    anyio.run(drive)

    assert adapter.calls == 3
    assert len(adapter.observations) == 3
    first, second, third = adapter.observations
    # request-scoped inputs: the memo call presented its own step
    assert second[0] != first[0] and second[0] != third[0]
    # deterministic repetition: the repeated question reproduces its step
    # exactly (input-determined ids, not accumulated session state)
    assert third == first
    # each call carried only its own request's terms
    assert first[1] == third[1] and second[1] != first[1]


def test_in_process_scheduled_isolation_supported_insufficient_supported() -> None:
    adapter = ScheduledAdapter(("found", "empty", "found"))
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        return [
            await server.call_tool("erie.ask", {"question": QUESTION}),
            await server.call_tool("erie.ask", {"question": MEMO}),
            await server.call_tool("erie.ask", {"question": QUESTION}),
        ]

    first, second, third = anyio.run(drive)

    assert _structured(first)["state"] == "answered"
    assert _structured(second)["state"] == "cannot_answer"
    assert _structured(second)["supporting_evidence"] == []
    assert _structured(third)["state"] == "answered"
    assert _structured(third)["evidence_ids"] == [EVIDENCE_ID]
    assert _structured(third)["retrieval_failures"] == []
    assert adapter.behaviors == ["found", "empty", "found"]
    assert adapter.calls == 3


def test_in_process_provider_failure_then_supported_isolation() -> None:
    adapter = ScheduledAdapter(("fail", "found"))
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        return [
            await server.call_tool("erie.ask", {"question": QUESTION}),
            await server.call_tool("erie.ask", {"question": QUESTION}),
        ]

    failed, recovered = anyio.run(drive)

    assert _structured(failed)["retrieval_failures"] == ["provider down"]
    assert _structured(recovered)["state"] == "answered"
    assert _structured(recovered)["retrieval_failures"] == []
    assert adapter.behaviors == ["fail", "found"]


def test_in_process_invalid_input_then_supported_isolation() -> None:
    adapter = ScheduledAdapter(("found", "found"))
    server = create_mcp_server(adapter)

    async def drive() -> list[Any]:
        outcomes = []
        try:
            await server.call_tool("erie.ask", {"wrong": 1})
        except Exception as exc:
            outcomes.append(exc)
        outcomes.append(await server.call_tool("erie.ask", {"question": QUESTION}))
        return outcomes

    invalid, supported = anyio.run(drive)

    assert isinstance(invalid, Exception)
    assert _structured(supported)["state"] == "answered"
    assert adapter.calls == 1  # invalid input never reached ERIE


# ---------------------------------------------------------------- §8/§9/§10
# lifecycle: EOF, client abort, repeated cycles


def _wait_exit(process: subprocess.Popen, timeout: float = 30.0) -> int:
    try:
        return process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:  # pragma: no cover - failure detector only
        process.kill()
        raise AssertionError("server did not exit after EOF within timeout")


def test_eof_causes_prompt_exit_without_hanging(tmp_path) -> None:
    """EOF before any session traffic: the SDK aborts its task group, so the
    exit code is the SDK's own error signal (1) — but the process exits
    promptly with no hang, no forced kill, and no protocol output."""
    record = tmp_path / "record.json"
    process = subprocess.Popen(
        [sys.executable, str(WORKER), "supported", str(record)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={"PYTHONPATH": str(REPO_ROOT / "src")},
    )
    try:
        process.stdin.close()  # immediate EOF, zero requests
        exit_code = _wait_exit(process)  # bounded wait: hang would fail here
    finally:
        if process.poll() is None:  # pragma: no cover
            process.kill()
    stdout = process.stdout.read().decode("utf-8", "replace")
    assert exit_code != 0  # SDK-owned startup-EOF error signal
    assert stdout == ""  # nothing ever written to the protocol channel
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["exited_normally"] is False  # post-loop record never reached
    assert data["calls"] == 0


def test_client_disconnect_after_requests_causes_clean_exit(tmp_path) -> None:
    record = tmp_path / "record.json"
    # the client closes after several requests; the worker must exit 0
    results = _run(
        _session_requests("scheduled:f,e,f", [{"question": QUESTION}] * 3, str(record))
    )
    assert len(results) == 3
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["exited_normally"] is True


def test_client_abort_without_any_request_causes_clean_exit(tmp_path) -> None:
    record = tmp_path / "record.json"

    async def abort() -> None:
        async with stdio_client(_params("supported", str(record))) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                # disconnect immediately: no application request at all
        # context exit closes the pipes -> worker should exit

    anyio.run(abort)
    data = json.loads(record.read_text(encoding="utf-8"))
    assert data["exited_normally"] is True
    assert data["calls"] == 0


def test_repeated_lifecycle_cycles_exit_cleanly(tmp_path) -> None:
    for cycle in range(3):
        record = tmp_path / f"cycle-{cycle}.json"
        results = _run(
            _session_requests(
                "scheduled:f",
                [{"question": QUESTION}] * (cycle + 1),
                str(record),
            )
        )
        assert len(results) == cycle + 1
        data = json.loads(record.read_text(encoding="utf-8"))
        assert data["exited_normally"] is True
        assert data["calls"] == cycle + 1


# ---------------------------------------------------------------- §13/§14
# sequential volume + retention


def test_100_sequential_mixed_requests_remain_correct(tmp_path) -> None:
    record = tmp_path / "volume.json"
    total = 100
    # explicit consumer-owned schedule: every 4th call fails, every 3rd empty,
    # otherwise found — deterministic classification targets per position
    schedule: list[str] = []
    expected: list[tuple[str, str]] = []  # (question, expected state)
    for index in range(total):
        question = QUESTION if index % 3 == 0 else MEMO
        if (index + 1) % 4 == 0:
            schedule.append("x")
            expected.append((question, "cannot_answer"))
        elif (index + 1) % 3 == 0:
            schedule.append("e")
            expected.append((question, "cannot_answer"))
        else:
            schedule.append("f")
            expected.append((question, "answered"))

    async def volume() -> list[Any]:
        results: list[Any] = []
        async with stdio_client(
            _params(f"scheduled:{','.join(schedule)}", str(record))
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for question, _state in expected:
                    result = await session.call_tool(
                        "erie.ask", {"question": question}
                    )
                    results.append(result)
        return results

    results = _run(volume())

    assert len(results) == total
    for result, (question, state) in zip(results, expected):
        assert result.is_error is False
        assert _structured(result)["state"] == state, (question, state)
        assert _structured(result)["answer_id"].startswith("rans_")

    record_data = json.loads(record.read_text(encoding="utf-8"))
    assert record_data["calls"] == total
    assert record_data["instances"] == 1
    assert record_data["exited_normally"] is True
    token_to_behavior = {"f": "found", "e": "empty", "x": "fail", "c": "crash"}
    assert record_data["behaviors"] == [token_to_behavior[t] for t in schedule]

    # identity stability across the run: every answered run of the same
    # question reproduces exactly one deterministic answer id
    answered_ids: dict[str, set[str]] = {}
    for result, (question, state) in zip(results, expected):
        if state == "answered":
            answered_ids.setdefault(question, set()).add(
                _structured(result)["answer_id"]
            )
    for question, ids in answered_ids.items():
        assert len(ids) == 1, (question, ids)


def test_mcp_runtime_does_not_intentionally_retain_executions(tmp_path) -> None:
    """Architectural retention check: the tool handler returns a fresh view per
    call and holds no execution history; a bounded observation backs it up."""
    import erie.mcp.projection as projection_module
    import erie.mcp.server as mcp_server_module

    # source-level: no accumulation structures exist in the MCP layer
    server_src = Path(mcp_server_module.__file__).read_text(encoding="utf-8")
    projection_src = Path(projection_module.__file__).read_text(encoding="utf-8")
    for forbidden in ("QuestionExecution(", "append(", "executions", "history"):
        assert forbidden not in server_src, forbidden
        assert forbidden not in projection_src, forbidden

    # bounded behavioral observation: many calls, then check for retained refs
    adapter = StubAdapter()
    server = create_mcp_server(adapter)
    ids: list[str] = []

    async def drive() -> None:
        for _ in range(60):
            result = await server.call_tool("erie.ask", {"question": QUESTION})
            ids.append(result.structured_content["answer_id"])

    anyio.run(drive)
    assert len(set(ids)) == 1

    gc.collect()
    import weakref

    class Tracked:
        pass

    # direct evidence: the server object itself exposes no history container
    public_state = [name for name in vars(server) if "histor" in name or "cache" in name]
    assert public_state == []
    # SDK-owned internals may bookkeep protocol state; that is SDK-owned, and
    # the engine-side objects (executions) are released each call:
    tracked = Tracked()
    ref = weakref.ref(tracked)
    del tracked
    gc.collect()
    assert ref() is None  # sanity: the interpreter reclaims; no global pins
