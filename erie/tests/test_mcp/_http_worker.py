"""HTTP worker for the MCP transport tests (not a test module).

Runs the ERIE MCP HTTP runner exactly as a consumer would: one process,
one blocking ``run_http_server`` call, real loopback TCP. First argv is the
adapter mode (``supported`` | ``insufficient`` | ``provider_failure``),
second argv is the side-file path for the record:

    {"pid": ..., "port": ..., "adapter": ...}

The worker picks a free port itself and publishes it through the side file
(ephemeral ports in tests; no hard-coded development port).
"""

from __future__ import annotations

import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _adapters import StubAdapter  # noqa: E402

from erie.mcp import run_http_server  # noqa: E402


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "supported"
    record = Path(sys.argv[2] if len(sys.argv) > 2 else "mixed_calls.json")
    adapter = {
        "supported": lambda: StubAdapter(),
        "insufficient": lambda: StubAdapter(found=False),
        "provider_failure": lambda: StubAdapter(failure="provider down"),
    }[mode]()
    port = _free_port()
    record.write_text(
        json.dumps(
            {"pid": __import__("os").getpid(), "port": port, "adapter": mode},
            indent=2,
        ),
        encoding="utf-8",
    )
    # blocks until interrupted (Ctrl+C semantics); the test harness sends
    # terminate() on Windows, where the process exits immediately
    run_http_server(adapter, host="127.0.0.1", port=port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
