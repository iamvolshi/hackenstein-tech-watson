"""Worker for the OCME 031 reference-provider MCP tests (not a test module).

Runs the ERIE MCP stdio server with the real first-party reference
provider, exactly as an MCP host would launch it. Mode is the first argv:

    fixture:<path-to-captured-response.json>
        the provider serves the frozen MediaWiki response captured from
        the live public API; the clock is fixed, so every identity is
        deterministic across processes and transports;
    dead
        the provider targets a connection-refused endpoint, proving the
        provider-failure-vs-insufficiency distinction across the wire.

EOF on stdin shuts the server down cleanly.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for path in (REPO_ROOT / "src", REPO_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from erie.mcp import run_stdio_server  # noqa: E402
from examples.wikipedia_provider import (  # noqa: E402
    WikipediaRetrievalAdapter,
)

FIXED_CLOCK = datetime(2026, 9, 28, 12, 0, 0, tzinfo=UTC)


def _fixture_transport(path: str):
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    payload = document["payload"]
    return lambda url: payload


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "dead"
    if mode.startswith("fixture:"):
        adapter = WikipediaRetrievalAdapter(
            transport=_fixture_transport(mode.split(":", 1)[1]),
            clock=lambda: FIXED_CLOCK,
        )
    elif mode == "dead":
        adapter = WikipediaRetrievalAdapter(
            api_url="http://127.0.0.1:1/w/api.php",
            timeout=0.2,
        )
    else:
        raise SystemExit(f"unknown mode: {mode!r}")
    run_stdio_server(adapter)
    return 0


if __name__ == "__main__":
    sys.exit(main())
