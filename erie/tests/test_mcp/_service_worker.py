"""Service-lifecycle worker for the OCME 025 restart/health tests (not a
test module).

Runs the ERIE MCP HTTP runner exactly as a supervised consumer would: one
process, one blocking ``run_http_server`` call, real loopback TCP, health
routes registered on the app it hands to the runner.

argv: [mode] [record_path] [port_override]

- ``mode``: ``supported`` (StubAdapter) — the lifecycle tests only need the
  canonical answered execution;
- ``record_path``: the worker publishes ``{"pid": ..., "port": ...}`` there
  before serving; the harness deletes the file before each launch;
- ``port_override``: optional supervisor-style pinned port (the
  port-conflict proof uses this to make the bind failure deterministic);
  when omitted the worker binds an ephemeral loopback port.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _adapters import StubAdapter  # noqa: E402

from erie.mcp import run_http_server  # noqa: E402


def main() -> int:
    # argv[1] (adapter mode) is part of the harness contract; only the
    # ``supported`` lifecycle is exercised here, so it is accepted and ignored.
    record = Path(sys.argv[2] if len(sys.argv) > 2 else "service_record.json")
    port_override = int(sys.argv[3]) if len(sys.argv) > 3 else None

    if port_override is not None:
        port = port_override
    else:
        import socket

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = int(sock.getsockname()[1])

    record.write_text(
        json.dumps({"pid": os.getpid(), "port": port}, indent=2),
        encoding="utf-8",
    )

    adapter = StubAdapter()
    run_http_server(adapter, host="127.0.0.1", port=port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
