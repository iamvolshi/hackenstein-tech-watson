"""In-process MCP server runtime tests.

Proves the server built on the official SDK: the ``erie.ask`` tool exists
with an ERIE-owned schema, dispatches into ``erie.application.execute_question``,
preserves deterministic identities across the SDK's structured result, and
keeps provider failures epistemic. Stdout cleanliness is proven by capturing
everything printed during construction, listing, and calls.
"""

from __future__ import annotations

import asyncio
import io
import json
from contextlib import redirect_stdout
from typing import Any

import pytest

from erie.mcp import create_mcp_server
from tests.test_mcp._adapters import (
    EVIDENCE_ID,
    EXCERPT,
    MEMO,
    QUESTION,
    RecordingAdapter,
    StubAdapter,
)

try:  # the official SDK is the optional [mcp] dependency
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - only hit without the extra installed
    MCPServer = None  # type: ignore[assignment]

pytestmark = pytest.mark.skipif(
    MCPServer is None, reason="official mcp SDK not installed (erie[mcp])"
)


def _server(adapter: Any) -> Any:
    return create_mcp_server(adapter)


def _call(server: Any, name: str, arguments: dict[str, Any]) -> Any:
    return asyncio.run(server.call_tool(name, arguments))


def server_call_direct(question: str) -> dict[str, Any]:
    """Run the same execution in-process without MCP, for identity parity."""
    from erie.application import execute_question
    from erie.mcp import project_execution

    return dict(project_execution(execute_question(question, StubAdapter())))


def test_server_is_an_sdk_server() -> None:
    server = _server(StubAdapter())
    assert isinstance(server, MCPServer)


def test_tool_catalog_and_input_schema() -> None:
    server = _server(StubAdapter())

    tools = asyncio.run(server.list_tools())

    assert [tool.name for tool in tools] == ["erie.ask"]
    schema = json.dumps(tools[0].model_dump(by_alias=True)["inputSchema"])
    assert '"question"' in schema
    assert '"type": "string"' in schema
    assert '"required"' in schema


def test_call_reaches_execute_question_exactly_once() -> None:
    adapter = RecordingAdapter()
    server = _server(adapter)

    result = _call(server, "erie.ask", {"question": QUESTION})

    assert adapter.calls == 1
    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "answered"
    assert structured["evidence_ids"] == [EVIDENCE_ID]


def test_call_preserves_deterministic_identities() -> None:
    direct = server_call_direct(QUESTION)
    via_mcp = _call(_server(StubAdapter()), "erie.ask", {"question": QUESTION})

    assert direct["target_id"] == via_mcp.structured_content["target_id"]
    assert direct["answer_id"] == via_mcp.structured_content["answer_id"]
    assert direct["trace_id"] == via_mcp.structured_content["trace_id"]
    assert direct["docket_id"] == via_mcp.structured_content["docket_id"]


def test_supported_call_structure() -> None:
    result = _call(_server(StubAdapter()), "erie.ask", {"question": QUESTION})

    structured = result.structured_content
    assert structured["state"] == "answered"
    assert structured["readiness_state"] == "ready"
    assert structured["supporting_evidence"][0]["excerpt"] == EXCERPT
    assert structured["unresolved_gaps"] == []
    assert structured["retrieval_failures"] == []


def test_insufficient_call_preserves_gap_without_failure_confusion() -> None:
    result = _call(
        _server(StubAdapter(found=False)), "erie.ask", {"question": MEMO}
    )

    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["readiness_state"] == "blocked_insufficient_evidence"
    assert len(structured["unresolved_gaps"]) == 1
    assert structured["retrieval_failures"] == []
    assert structured["supporting_evidence"] == []


def test_provider_failure_call_is_epistemic_not_an_error() -> None:
    result = _call(
        _server(StubAdapter(failure="provider down")),
        "erie.ask",
        {"question": QUESTION},
    )

    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"] == ["provider down"]


def test_invalid_input_is_a_protocol_error_not_epistemics() -> None:
    server = _server(StubAdapter())

    with pytest.raises(Exception) as excinfo:
        _call(server, "erie.ask", {"wrong": 1})
    assert "validation" in str(excinfo.value).lower()


def test_unknown_tool_is_rejected() -> None:
    server = _server(StubAdapter())

    with pytest.raises(Exception):
        _call(server, "erie.other", {"question": QUESTION})


def test_unexpected_adapter_crash_surfaces_as_epistemic_failure() -> None:
    """Engine semantics: any adapter exception becomes a FAILED step, so a
    crashing provider is an honest cannot-answer with the failure preserved —
    never a fabricated support and never a protocol error."""
    from tests.test_mcp._adapters import ExplodingAdapter

    result = _call(
        _server(ExplodingAdapter()), "erie.ask", {"question": QUESTION}
    )

    assert result.is_error is False
    structured = result.structured_content
    assert structured["state"] == "cannot_answer"
    assert structured["retrieval_failures"] == ["ZeroDivisionError: adapter exploded"]
    assert structured["supporting_evidence"] == []
    assert structured["unresolved_gaps"] != []


def test_stdout_stays_clean_across_server_construction_and_calls() -> None:
    """The stdio transport owns stdout; ERIE must not print there."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        adapter = StubAdapter()
        server = create_mcp_server(adapter)
        asyncio.run(server.list_tools())
        asyncio.run(server.call_tool("erie.ask", {"question": QUESTION}))
        asyncio.run(server.call_tool("erie.ask", {"question": MEMO}))
    assert buffer.getvalue() == ""
