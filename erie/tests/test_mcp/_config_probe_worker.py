"""Configuration probe worker for the OCME 027 operator-config tests (not a
test module).

Runs the ERIE MCP HTTP runner exactly as a supervised consumer would, in
modes the invalid-configuration and determinism tests need:

argv: [mode] [record_path] [extra]

- ``serve``:        ephemeral loopback port, default paths; publishes
                    ``{"pid": ..., "port": ...}`` before serving;
- ``healthpaths``:  pinned ephemeral port + non-default health paths taken
                    from ``extra`` (comma-separated live,ready);
- ``port0``:        ``port=0`` — the socket owner (uvicorn) attributes the
                    OS-chosen port on its own stream;
- ``badhost``:      an unresolvable host — the bind failure must fail the
                    process closed; the harness classifies the exit.

The record file is the only cross-process channel; nothing is inherited and
nothing is read from the environment beyond what the harness pins.
"""

from __future__ import annotations

import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _adapters import StubAdapter  # noqa: E402

from erie.mcp import run_http_server  # noqa: E402


def _ephemeral_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    mode = sys.argv[1]
    record = Path(sys.argv[2] if len(sys.argv) > 2 else "probe_record.json")
    extra = sys.argv[3] if len(sys.argv) > 3 else ""

    if mode == "healthpaths":
        live, ready = extra.split(",", 1)
        port = _ephemeral_port()
        record.write_text(
            json.dumps({"pid": os.getpid(), "port": port}, indent=2),
            encoding="utf-8",
        )
        run_http_server(
            StubAdapter(),
            host="127.0.0.1",
            port=port,
            health_live_path=live,
            health_ready_path=ready,
        )
        return 0

    port = _ephemeral_port()
    record.write_text(
        json.dumps({"pid": os.getpid(), "port": port}, indent=2),
        encoding="utf-8",
    )

    if mode == "serve":
        run_http_server(StubAdapter(), host="127.0.0.1", port=port)
    elif mode == "port0":
        run_http_server(StubAdapter(), host="127.0.0.1", port=0)
    elif mode == "badhost":
        run_http_server(StubAdapter(), host="no-such-host.invalid", port=39999)
    else:  # pragma: no cover
        raise SystemExit(f"unknown mode {mode!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
