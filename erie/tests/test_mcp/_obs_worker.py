"""Service worker with consumer-owned file logging for the OCME 026
observability tests (not a test module).

Identical service contract to ``_service_worker.py`` (one process, one
blocking ``run_http_server`` call, record file, optional pinned port), plus
argv[4] = a log file path: the "consumer" configures handlers/format/
destination/severity HERE and only here — library-owned ERIE code never
configures logging. The operational event stream lands in that file so the
harness can observe events across process restarts.

argv: [mode] [record_path] [port_override] [log_path]
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tests" / "test_mcp"))

from _adapters import StubAdapter  # noqa: E402

from erie.mcp import run_http_server  # noqa: E402


def main() -> int:
    # argv[1] (adapter mode) is part of the harness contract; only the
    # ``supported`` lifecycle is exercised here, so it is accepted and ignored.
    record = Path(sys.argv[2] if len(sys.argv) > 2 else "service_record.json")
    port_override = (
        int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] else None
    )
    log_path = sys.argv[4] if len(sys.argv) > 4 else None

    if log_path is not None:
        # Consumer-owned logging configuration (library code never does
        # this): the operational event stream goes to a file at INFO.
        logging.basicConfig(
            filename=log_path,
            level=logging.INFO,
            format="%(asctime)s %(name)s %(levelname)s %(message)s",
        )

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
