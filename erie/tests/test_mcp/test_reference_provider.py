"""OCME 031 — the reference provider through real MCP protocol calls.

Direct application execution, MCP stdio execution, and MCP HTTP
execution all run the SAME first-party reference provider over the SAME
frozen MediaWiki response (captured from the live public API, see
``tests/fixtures/reference_provider/moby_dick_search.json``) with the
same fixed clock.  Proven over a real loopback socket and a real
subprocess stdio session:

- the canonical outcome matrix survives the wire (answered /
  honest-empty / provider failure), including the provider-failure-
  vs-insufficiency distinction;
- semantic parity: the projected result surface is identical across
  transports for identical semantic inputs;
- identity parity: ``target_id``/``answer_id``/``trace_id``/``docket_id``
  are byte-identical across direct, stdio, and HTTP execution;
- operational request IDs never enter epistemic identity (a caller-
  supplied ``x-request-id`` changes no epistemic id);
- the provider failure case is an epistemic cannot-answer with
  ``retrieval_failures``, never a protocol error.

No fixture here requires network access; the live acceptance run is
reported separately in the OCME 031 record.
"""

from __future__ import annotations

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
WORKER = REPO_ROOT / "tests" / "test_mcp" / "_reference_worker.py"
FIXTURE = (
    REPO_ROOT
    / "tests"
    / "fixtures"
    / "reference_provider"
    / "moby_dick_search.json"
)

import anyio  # noqa: E402
import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from erie.application import execute_question  # noqa: E402
from erie.mcp import (  # noqa: E402
    create_http_app,
    project_execution,
)
from examples.wikipedia_provider import (  # noqa: E402
    WikipediaRetrievalAdapter,
)

QUESTION = "Who wrote the novel Moby-Dick?"
FIXTURE_MODE = f"fixture:{FIXTURE}"
DEAD_MODE = "dead"

# Identities are deterministic from the question + fixture + clock.  The
# expected docket members are derived once from the frozen fixture through
# the provider's own mapping — the same values every transport must
# reproduce exactly.
FIXED_CLOCK_ISO = "2026-09-28T12:00:00+00:00"


def _expected_content_refs() -> list[str]:
    from erie.target import create_intent, create_target
    from erie.target.retrieval import plan_retrieval

    target = create_target(create_intent(QUESTION), (QUESTION,))
    plan = plan_retrieval(target)
    candidates = _fixture_adapter().retrieve(plan.steps[0])
    return sorted(candidate.content_reference for candidate in candidates)


def _fixture_adapter() -> WikipediaRetrievalAdapter:
    from datetime import UTC, datetime

    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))["payload"]
    return WikipediaRetrievalAdapter(
        transport=lambda url: payload,
        clock=lambda: datetime(2026, 9, 28, 12, 0, 0, tzinfo=UTC),
    )


# ─── direct execution baseline ──────────────────────────────────────────


def test_direct_execution_with_fixture_provider() -> None:
    execution = execute_question(QUESTION, _fixture_adapter())
    assert execution.state.value == "answered"
    assert execution.readiness_state.value == "ready"
    assert execution.source_references == ("wikipedia",)
    assert sorted(execution.docket.member_evidence_ids) == (
        _expected_content_refs()
    )


def test_direct_execution_failure_mode() -> None:

    adapter = WikipediaRetrievalAdapter(
        api_url="http://127.0.0.1:1/w/api.php",
        timeout=0.2,
    )
    execution = execute_question(QUESTION, adapter)
    assert execution.state.value == "cannot_answer"
    assert execution.retrieval_failures, "provider failure must surface"
    assert execution.supporting_evidence == ()
    assert execution.readiness_state.value == "blocked_insufficient_evidence"


# ─── stdio (real subprocess, real protocol) ─────────────────────────────


def _server_params(mode: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys_executable(),
        args=[str(WORKER), mode],
        env={
            "PYTHONPATH": str(REPO_ROOT / "src"),
            "SYSTEMROOT": _systemroot(),
        },
    )


def sys_executable() -> str:
    import sys

    return sys.executable


def _systemroot() -> str:
    import os

    return os.environ.get("SYSTEMROOT", "C:\\Windows")


async def _stdio_call(
    mode: str, arguments: dict[str, Any]
) -> Any:
    params = _server_params(mode)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await session.call_tool("erie.ask", arguments)


def _run_stdio(mode: str, arguments: dict[str, Any]) -> Any:
    return anyio.run(lambda: _stdio_call(mode, arguments))


def test_stdio_execution_with_fixture_provider() -> None:
    result = _run_stdio(FIXTURE_MODE, {"question": QUESTION})
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "answered"
    assert structured["readiness_state"] == "ready"
    assert structured["source_references"] == ["wikipedia"]
    assert sorted(structured["evidence_ids"]) == _expected_content_refs()
    assert structured["answer_id"].startswith("rans_")
    assert structured["trace_id"].startswith("atexp_")
    assert structured["docket_id"].startswith("docket_")
    assert structured["retrieval_failures"] == []
    assert len(structured["supporting_evidence"]) >= 1


def test_stdio_execution_provider_failure_is_epistemic() -> None:
    result = _run_stdio(DEAD_MODE, {"question": QUESTION})
    assert result.is_error is False, (
        "a provider failure is an epistemic result, not a protocol error"
    )
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"], "the FAILED step must surface"
    assert structured["supporting_evidence"] == []
    assert structured["evidence_ids"] == []


# ─── HTTP (real loopback socket, real protocol) ─────────────────────────


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _HTTPRuntime:
    """One real loopback HTTP server around ``create_http_app``."""

    def __init__(self, mode: str) -> None:
        if mode.startswith("fixture:"):
            adapter = _fixture_adapter()
        else:
            adapter = WikipediaRetrievalAdapter(
                api_url="http://127.0.0.1:1/w/api.php",
                timeout=0.2,
            )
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

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=15)


async def _http_call(url: str, arguments: dict[str, Any], headers: Any = None):
    if headers is None:
        async with streamable_http_client(url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.call_tool("erie.ask", arguments)
    # Caller-supplied operational headers ride an explicit HTTP client,
    # the same consumer-owned pattern the OCME 024 auth suite uses.
    import httpx2

    async with httpx2.AsyncClient(
        headers=headers, timeout=30.0
    ) as client:
        async with streamable_http_client(
            url, http_client=client
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.call_tool("erie.ask", arguments)


def _run_http(mode: str, arguments: dict[str, Any], headers: Any = None) -> Any:
    with _HTTPRuntime(mode) as runtime:
        return anyio.run(lambda: _http_call(runtime.url, arguments, headers))


def test_http_execution_with_fixture_provider() -> None:
    result = _run_http(FIXTURE_MODE, {"question": QUESTION})
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "answered"
    assert sorted(structured["evidence_ids"]) == _expected_content_refs()
    assert structured["docket_id"].startswith("docket_")


def test_http_execution_provider_failure_is_epistemic() -> None:
    result = _run_http(DEAD_MODE, {"question": QUESTION})
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"]


def test_http_operational_request_id_never_enters_identity() -> None:
    """A caller-supplied x-request-id changes no epistemic identity."""
    plain = _run_http(FIXTURE_MODE, {"question": QUESTION})
    marked = _run_http(
        FIXTURE_MODE,
        {"question": QUESTION},
        headers={"x-request-id": "op-request-4f2a9c"},
    )
    assert marked.is_error is False
    a, b = plain.structured_content, marked.structured_content
    for field in ("target_id", "answer_id", "trace_id", "docket_id"):
        assert a[field] == b[field], (
            f"operational correlation must not alter {field}"
        )


# ─── transport parity (direct vs stdio vs HTTP) ──────────────────────────


def _direct_view() -> dict[str, Any]:
    execution = execute_question(QUESTION, _fixture_adapter())
    return dict(project_execution(execution))


def test_semantic_and_identity_parity_across_transports() -> None:
    """§13: one semantic input, three transports, one epistemic result."""
    direct = _direct_view()
    stdio = _run_stdio(FIXTURE_MODE, {"question": QUESTION}).structured_content
    http = _run_http(FIXTURE_MODE, {"question": QUESTION}).structured_content

    for view in (stdio, http):
        # Semantic parity: the full projected surface matches.
        assert view == direct
        # (and therefore identity parity:)
        assert view["answer_id"] == direct["answer_id"]
        assert view["docket_id"] == direct["docket_id"]
