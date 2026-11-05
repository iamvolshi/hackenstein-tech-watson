"""Stdio worker for the OCME 022 cancellation comparison (not a test module).

Runs the ERIE MCP stdio server with a consumer adapter whose retrieval holds
for ``hold_seconds`` (bounded by the adapter itself — consumer-owned policy),
then writes a completion record so the harness can observe whether the
in-flight server-side execution finished after the client disappeared.

argv: [hold_seconds] [record_path]
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _adapters import StubAdapter  # noqa: E402

from erie.mcp import run_stdio_server  # noqa: E402


class BoundedHoldAdapter(StubAdapter):
    """Returns evidence after a bounded hold — consumer-owned bound."""

    def __init__(self, hold_seconds: float) -> None:
        super().__init__()
        self._hold_seconds = hold_seconds
        self._lock = threading.Lock()
        self.completed_calls = 0

    def retrieve(self, step):  # type: ignore[override]
        time.sleep(self._hold_seconds)
        result = super().retrieve(step)
        with self._lock:
            self.completed_calls += 1
        return result


def main() -> int:
    hold = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
    record = Path(sys.argv[2] if len(sys.argv) > 2 else "cancel_record.json")
    adapter = BoundedHoldAdapter(hold)
    record.write_text(
        json.dumps({"pid": __import__("os").getpid(), "started": True}),
        encoding="utf-8",
    )
    run_stdio_server(adapter)
    # run() returned (client EOF observed); record what the server-side
    # worker actually did
    record.write_text(
        json.dumps(
            {
                "pid": __import__("os").getpid(),
                "started": True,
                "run_returned": True,
                "completed_calls": adapter.completed_calls,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
