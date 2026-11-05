"""Stdio worker for the MCP protocol tests (not a test module).

Runs the ERIE MCP stdio server with a consumer-selected deterministic
adapter, exactly as an MCP host would launch it. Mode is the first argv:

    supported | insufficient | provider_failure          (017 fixed modes)
    scheduled:<csv> [:record]                            (018 per-call script)
    crash:<csv> [:record]                                (explicit crash schedule)

Schedules are comma-separated: f=found, e=empty, x=RetrievalError,
c=unexpected crash. Optional record path (default mixed_calls.json) receives
explicit call/transition records. EOF on stdin shuts the server down cleanly.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _adapters import (  # noqa: E402
    ConcurrentKeyedAdapter,
    CrashAdapter,
    ScheduledAdapter,
    StubAdapter,
)

from erie.mcp import run_stdio_server  # noqa: E402


def _schedule(values: str) -> tuple[str, ...]:
    mapping = {"f": "found", "e": "empty", "x": "fail", "c": "crash"}
    return tuple(mapping[token] for token in values.split(","))


def _record(path: str, adapter: object, *, exited_normally: bool) -> None:
    Path(path).write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "calls": getattr(adapter, "calls", 0),
                "instances": 1,
                "behaviors": list(getattr(adapter, "behaviors", [])),
                "exited_normally": exited_normally,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "supported"
    record = sys.argv[2] if len(sys.argv) > 2 else "mixed_calls.json"

    if mode.startswith("scheduled:"):
        adapter = ScheduledAdapter(_schedule(mode.split(":", 1)[1]))
    elif mode.startswith("crash:"):
        adapter = CrashAdapter(_schedule(mode.split(":", 1)[1]))
    elif mode == "concurrent":
        adapter = ConcurrentKeyedAdapter()
    else:
        adapter = {
            "supported": lambda: StubAdapter(),
            "insufficient": lambda: StubAdapter(found=False),
            "provider_failure": lambda: StubAdapter(failure="provider down"),
        }[mode]()

    _record(record, adapter, exited_normally=False)
    run_stdio_server(adapter)
    _record(record, adapter, exited_normally=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
