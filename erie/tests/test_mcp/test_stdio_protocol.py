"""Real stdio protocol test: the ERIE MCP server over a live subprocess.

Launches ``run_stdio_server`` in a fresh interpreter (exactly how an MCP host
would), connects the official SDK's stdio client, and proves a complete MCP
session: initialize, tools/list, three canonical erie.ask calls, and EOF
shutdown. This is protocol acceptance, not handler unit-testing.
"""

from __future__ import annotations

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

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from tests.test_mcp._adapters import (  # noqa: E402
    EVIDENCE_ID,
    MEMO,
    QUESTION,
)


def _worker_args(mode: str) -> list[str]:
    return [sys.executable, str(WORKER), mode]


def _server_params(mode: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=[str(WORKER), mode],
        env={
            "PYTHONPATH": str(REPO_ROOT / "src"),
        },
    )


async def _run_session(
    mode: str, calls: list[tuple[str, dict[str, Any]]]
) -> list[Any]:
    params = _server_params(mode)
    results: list[Any] = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            results.append(tools)
            for name, arguments in calls:
                results.append(await session.call_tool(name, arguments))
    return results


def _run(mode: str, calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
    import anyio

    return anyio.run(lambda: _run_session(mode, calls))


def test_full_stdio_session_supported() -> None:
    tools, result = _run("supported", [("erie.ask", {"question": QUESTION})])

    assert [tool.name for tool in tools.tools] == ["erie.ask"]
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "answered"
    assert structured["evidence_ids"] == [EVIDENCE_ID]
    assert structured["answer_id"].startswith("rans_")
    assert structured["trace_id"].startswith("atexp_")
    assert structured["docket_id"].startswith("docket_")


def test_full_stdio_session_insufficient() -> None:
    _, result = _run("insufficient", [("erie.ask", {"question": MEMO})])

    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["readiness_state"] == "blocked_insufficient_evidence"
    assert len(structured["unresolved_gaps"]) == 1
    assert structured["retrieval_failures"] == []


def test_full_stdio_session_provider_failure_is_epistemic() -> None:
    _, result = _run(
        "provider_failure", [("erie.ask", {"question": QUESTION})]
    )

    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"] == ["provider down"]
    assert len(structured["unresolved_gaps"]) == 1


def test_full_stdio_session_invalid_input_is_protocol_error() -> None:
    _, result = _run("supported", [("erie.ask", {"wrong": 1})])

    assert result.is_error is True
    text = result.content[0].text
    assert "validation" in text.lower() or "required" in text.lower()


def test_server_shuts_down_on_client_close() -> None:
    """The worker must exit cleanly once the client closes the stdio pipe."""
    probe = subprocess.run(
        _worker_args("supported"),
        input="",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert probe.returncode == 0, probe.stderr
    assert probe.stdout == ""  # nothing printed to the protocol channel
