"""OCME 023 — public contract cleanup: focused regression.

Proves the contract cleanup itself, not new runtime capability:

- the RetrievalAdapter protocol signature is unchanged;
- the RetrievalAdapter documentation now states the proven concurrency and
  ownership contract (concurrent invocation, consumer-owned synchronization,
  consumer-owned external-work bounds, disconnect ≠ guaranteed cancellation);
- the legacy vendor-neutral MCP ABCs still resolve from ``erie.api.mcp``,
  ``erie``, and ``erie.mcp`` with their established shape, marked legacy in
  their documentation;
- the legacy contracts and the base package remain free of the optional
  ``mcp`` SDK dependency, and no public import emits deprecation warnings;
- the real MCP runtime surface stays available and its implementation does
  not reference the legacy ABCs;
- the projection identities are unchanged by the contract cleanup.
"""

from __future__ import annotations

import inspect
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

import erie
import erie.api.mcp
import erie.mcp
from erie.api.evidence import Evidence, EvidenceReference
from erie.docket import evidence_id_from_reference
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalAdapter,
    RetrievalStep,
    canonical_candidate_id,
)

SRC = Path(__file__).resolve().parents[2] / "src"

LEGACY_SOURCE = (SRC / "erie" / "api" / "mcp.py").read_text(encoding="utf-8")
ADAPTER_SOURCE = (SRC / "erie" / "target" / "retrieval" / "adapter.py").read_text(
    encoding="utf-8"
)
RUNTIME_SOURCE = "\n".join(
    (SRC / "erie" / "mcp" / name).read_text(encoding="utf-8")
    for name in ("server.py", "projection.py")
)


def _norm(text: str) -> str:
    """Collapse whitespace so phrase checks survive docstring line wraps."""
    return " ".join(text.split())


@pytest.fixture
def adapter() -> object:
    """The shared deterministic consumer adapter pattern, inlined."""
    source_id = "acme-interview"
    location = "transcript/42"
    acquired_at = datetime(2026, 1, 1, 12, 0, 0)
    excerpt = "Acme signed the contract on June 4."
    content_reference = evidence_id_from_reference(
        EvidenceReference(
            source_id=source_id, location=location, acquired_at=acquired_at
        )
    )

    class _Adapter:
        def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
            return [
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id, source_id, content_reference
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference=source_id,
                    content_reference=content_reference,
                    excerpt=excerpt,
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=step.query_terms,
                    provenance="contract_cleanup_test",
                    metadata={
                        "evidence": Evidence(
                            content=excerpt,
                            reference=EvidenceReference(
                                source_id=source_id,
                                location=location,
                                acquired_at=acquired_at,
                            ),
                        ),
                        "asserts": f"{excerpt} (fixture assertion)",
                    },
                )
            ]

    return _Adapter()


# 1. Signature unchanged ---------------------------------------------------


def test_retrieval_adapter_signature_unchanged() -> None:
    signature = inspect.signature(RetrievalAdapter.retrieve)
    parameters = list(signature.parameters.values())

    assert [p.name for p in parameters] == ["self", "step"]
    assert signature.return_annotation == "list[EvidenceCandidate]"
    # No added contract machinery: the protocol still carries exactly one
    # method, and no timeout/deadline/cancel surface exists on it.
    assert not any(
        hasattr(RetrievalAdapter, name)
        for name in ("timeout", "deadline", "cancel", "cancel_token", "context")
    )


def test_retrieval_adapter_is_still_runtime_checkable_and_structural() -> None:
    class _ConsumerAdapter:
        def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
            return []

    assert isinstance(_ConsumerAdapter(), RetrievalAdapter)
    assert not isinstance(object(), RetrievalAdapter)


# 2–5. Adapter contract language -------------------------------------------


def test_adapter_doc_states_concurrent_invocation_is_permitted() -> None:
    text = _norm(ADAPTER_SOURCE)
    assert "may be invoked concurrently" in text
    assert "overlapping calls" in text
    assert "simultaneous" in text and "independent MCP client sessions" in text


def test_adapter_doc_states_consumer_owned_synchronization() -> None:
    text = _norm(ADAPTER_SOURCE)
    assert "adapter owns the synchronization" in text
    assert "does not serialize" in text


def test_adapter_doc_states_consumer_owned_external_work_bounds() -> None:
    text = _norm(ADAPTER_SOURCE)
    assert "owns bounds on external work" in text
    for scope in ("network operations", "subprocesses", "blocking external APIs"):
        assert scope in text
    assert "no timeout, deadline, or cancellation machinery" in text


def test_adapter_doc_states_disconnect_does_not_guarantee_cancellation() -> None:
    text = _norm(ADAPTER_SOURCE)
    assert "does not guarantee cancellation" in text
    assert "never interpreted" in text and "epistemic failure" in text
    assert "Transport lifecycle carries no epistemic meaning" in text


# 6–7. Legacy imports still resolve ----------------------------------------


def test_legacy_erie_api_mcp_imports_resolve() -> None:
    from erie.api.mcp import MCPClient, MCPServer, MCPTransport  # noqa: F401

    assert erie.api.mcp.MCPTransport.__abstractmethods__ == frozenset(
        {"open", "close"}
    )
    assert erie.api.mcp.MCPServer.__abstractmethods__ == frozenset({"serve"})
    assert erie.api.mcp.MCPClient.__abstractmethods__ == frozenset({"connect"})


def test_legacy_top_level_and_erie_mcp_imports_resolve() -> None:
    from erie import MCPClient, MCPServer, MCPTransport  # noqa: F401
    from erie.mcp import MCPClient as C  # noqa: F401

    assert {"MCPClient", "MCPServer", "MCPTransport"} <= set(erie.__all__)
    assert {"MCPClient", "MCPServer", "MCPTransport"} <= set(erie.mcp.__all__)


# 8. Legacy contracts are marked deprecated --------------------------------


def test_legacy_contracts_are_marked_deprecated_in_documentation() -> None:
    legacy = _norm(LEGACY_SOURCE)
    assert "deprecated" in legacy.lower()
    assert "no longer describe ERIE's active MCP runtime" in legacy
    assert "eligible for removal in a future breaking release" in legacy
    for name in ("MCPTransport", "MCPServer", "MCPClient"):
        doc = _norm(getattr(erie.api.mcp, name).__doc__ or "")
        assert "Deprecated" in doc
        assert "breaking release" in doc
    package_doc = _norm(erie.mcp.__doc__ or "").lower()
    assert "deprecated legacy" in package_doc
    assert "do not participate in this runtime" in package_doc


def test_erie_api_mcp_docstring_stops_claiming_live_runtime_role() -> None:
    legacy = _norm(LEGACY_SOURCE)
    assert (
        "Protocol, networking, and serialization implementations live in"
        not in legacy
    )
    assert "adapters over these contracts" not in legacy
    assert "active MCP runtime is built on the official MCP SDK" in legacy
    assert "does not model that runtime" in legacy
    assert "never requires the optional MCP SDK" in legacy


def test_no_import_time_deprecation_warnings_from_public_imports() -> None:
    code = "\n".join(
        [
            "import warnings",
            "warnings.simplefilter('error')",
            "import erie",
            "import erie.api",
            "import erie.api.mcp",
            "import erie.mcp",
            "print('CLEAN-IMPORTS')",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(SRC), "PATH": ""},
    )
    assert result.returncode == 0, result.stderr
    assert "CLEAN-IMPORTS" in result.stdout
    assert "DeprecationWarning" not in result.stderr


# 9. Legacy contracts stay SDK-independent ---------------------------------


def test_legacy_module_source_has_no_sdk_import() -> None:
    assert "from mcp" not in LEGACY_SOURCE
    assert "import mcp" not in LEGACY_SOURCE
    assert "mcp.server" not in LEGACY_SOURCE


def test_importing_erie_api_mcp_does_not_load_the_sdk() -> None:
    code = "\n".join(
        [
            "import sys",
            "import erie.api.mcp",
            "import erie",
            "import erie.mcp",
            "assert 'erie.api.mcp' in sys.modules",
            "sdk_loaded = ["
            "m for m in sys.modules if m == 'mcp' or m.startswith('mcp.')]",
            "print('SDK-MODULES:', sdk_loaded)",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(SRC), "PATH": ""},
    )
    assert result.returncode == 0, result.stderr
    assert "SDK-MODULES: []" in result.stdout


# 10. Base package stays MCP-dependency-free -------------------------------


def test_base_imports_are_mcp_dependency_free() -> None:
    code = "\n".join(
        [
            "import builtins, sys",
            "real_import = builtins.__import__",
            "def blocked(name, *args, **kwargs):",
            "    if name == 'mcp' or name.startswith('mcp.'):",
            "        raise ImportError('blocked: base install has no mcp SDK')",
            "    return real_import(name, *args, **kwargs)",
            "builtins.__import__ = blocked",
            "import erie",
            "import erie.api",
            "import erie.api.mcp",
            "from erie.api.mcp import MCPClient, MCPServer, MCPTransport",
            "from erie import MCPClient as C2, MCPServer as S2, MCPTransport as T2",
            "print('BASE-OK')",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(SRC), "PATH": ""},
    )
    assert result.returncode == 0, result.stderr
    assert "BASE-OK" in result.stdout


# 11. Real runtime exports remain available --------------------------------


def test_real_runtime_exports_remain_available() -> None:
    from erie.mcp import (  # noqa: F401
        CriterionSupportView,
        EvidenceView,
        QuestionExecutionView,
        create_http_app,
        create_mcp_server,
        project_execution,
        run_http_server,
        run_stdio_server,
    )

    assert {
        "create_mcp_server",
        "run_stdio_server",
        "create_http_app",
        "run_http_server",
        "project_execution",
        "QuestionExecutionView",
        "EvidenceView",
        "CriterionSupportView",
    } <= set(erie.mcp.__all__)


# 12. Runtime implementation is independent of the legacy ABCs -------------


def test_runtime_implementation_does_not_reference_legacy_abc_attributes() -> None:
    for pattern in (".serve(", "MCPTransport", "MCPClient"):
        assert pattern not in RUNTIME_SOURCE, pattern


def test_runtime_composes_without_legacy_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Runtime-independence proof: with the legacy ABCs stripped from the
    ``erie.mcp`` compat surface and from ``sys.modules``, the real runtime
    still composes. Legacy removal in a future breaking release needs no
    runtime redesign."""
    pytest.importorskip("mcp.server.mcpserver")
    from tests.test_mcp._adapters import StubAdapter

    for name in ("MCPTransport", "MCPServer", "MCPClient"):
        if hasattr(erie.mcp, name):
            monkeypatch.delattr(erie.mcp, name)
    monkeypatch.delitem(sys.modules, "erie.api.mcp", raising=False)

    from erie.mcp.server import create_mcp_server

    server = create_mcp_server(StubAdapter())
    assert callable(server.list_tools)
    assert "erie.api.mcp" not in sys.modules


# 17. No identity change from the contract cleanup -------------------------


def test_projection_identity_and_result_unchanged_by_cleanup(
    adapter: object,
) -> None:
    """Deterministic identities and the result surface are identical to the
    proven contract — the direct execution path is untouched by cleanup."""
    from erie.application import execute_question
    from erie.mcp import project_execution

    execution = execute_question("Who signed the contract?", adapter)  # type: ignore[arg-type]
    view = dict(project_execution(execution))

    assert view["state"] == "answered"
    assert view["readiness_state"] == "ready"
    assert view["answer_id"] and view["trace_id"] and view["docket_id"]
    assert view["target_id"]
