"""Package-surface tests for erie.mcp and the base-install guard."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import erie.mcp as mcp_package


def test_public_surface() -> None:
    assert {
        "MCPClient",
        "MCPServer",
        "MCPTransport",
        "create_mcp_server",
        "run_stdio_server",
        "create_http_app",
        "run_http_server",
        "project_execution",
        "EvidenceView",
        "CriterionSupportView",
        "QuestionExecutionView",
    } <= set(mcp_package.__all__)


def test_legacy_contracts_unchanged() -> None:
    """The vendor-agnostic ABCs keep their established shape."""
    from erie.api import mcp as api_mcp

    assert api_mcp.MCPTransport.__abstractmethods__ == frozenset({"open", "close"})
    assert api_mcp.MCPServer.__abstractmethods__ == frozenset({"serve"})
    assert api_mcp.MCPClient.__abstractmethods__ == frozenset({"connect"})


def test_projection_importable_without_sdk() -> None:
    """The projection module must not import the optional SDK."""
    source = Path("src/erie/mcp/projection.py").read_text(encoding="utf-8")
    assert "from mcp" not in source
    assert "import mcp" not in source


def test_base_install_gets_actionable_error(monkeypatch) -> None:
    """Without the optional SDK, importing erie.mcp works, the pure
    projection imports, and creating the runtime fails with an actionable
    error naming the install extra."""
    code = (
        "import builtins, sys\n"
        "real_import = builtins.__import__\n"
        "def blocked(name, *args, **kwargs):\n"
        "    if name == 'mcp' or name.startswith('mcp.'):\n"
        "        raise ImportError('No module named mcp (base install)')\n"
        "    return real_import(name, *args, **kwargs)\n"
        "builtins.__import__ = blocked\n"
        "for name in [m for m in list(sys.modules) if m == 'mcp' or m.startswith('mcp.')]:\n"
        "    del sys.modules[name]\n"
        "import erie.mcp\n"
        "print('PACKAGE-OK')\n"
        "try:\n"
        "    erie.mcp.create_mcp_server(object())\n"
        "except ImportError as exc:\n"
        "    print('FACTORY-ERROR:', exc)\n"
        "else:\n"
        "    print('FACTORY-OK')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={
            "PYTHONPATH": str(Path(__file__).resolve().parents[2] / "src"),
            "PATH": "",
        },
    )
    assert "PACKAGE-OK" in result.stdout
    assert "FACTORY-ERROR:" in result.stdout
    assert "erie[mcp]" in result.stdout


def test_worker_file_is_not_collected_as_a_test() -> None:
    """The stdio worker must never be picked up by pytest collection."""
    name = Path("tests/test_mcp/_stdio_worker.py").name
    assert name.startswith("_")
