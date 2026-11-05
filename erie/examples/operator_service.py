"""Operator example — supervised foreground launch of ERIE's MCP service.

OCME 027 reference: the smallest reproducible service launch using only the
public ERIE API. This file is an operator template, not a second runtime:
everything it does is one call to ``run_http_server`` plus the consumer-owned
decisions around it.

What each layer owns (see ``docs/operations.md`` for the full contract):

- ERIE owns the MCP composition: the ``erie.ask`` tool, health routes,
  request correlation, and the bounded ``erie.mcp`` event stream.
- The consumer (this file, when you adapt it) owns the adapter, the
  credential policy, logging handlers/destination/severity, and the choice
  to bind beyond loopback.
- The process supervisor owns restart, kill-after-deadline, and stdout/stderr
  capture. This script does not daemonize and does not restart itself.

Launch (from anywhere; ERIE must be installed — no source checkout needed):

    pip install "erie[mcp]"
    python operator_service.py --port 8800 --store evidence.json

Then verify and stop it like any foreground service:

    curl http://127.0.0.1:8800/health/ready   # {"status": "ok"}
    # stop with your console signal (Ctrl+C / SIGTERM); the runner drains
    # in-flight work for up to ``--graceful`` seconds, then exits.

Optional authentication belongs in consumer code, before the call — pass an
official-SDK ``TokenVerifier`` and ``AuthSettings`` (see the comment inside
``serve``). There is no default credential and ERIE loads none implicitly.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    # Run as a script: make the repo root importable for the sibling
    # reference adapter (same convention as examples/wikipedia_provider.py).
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from erie.mcp import run_http_server  # noqa: E402
from examples.erie_consumer import (  # noqa: E402
    StoreRetrievalAdapter,
    load_assertions,
    load_evidence_store,
)

__all__ = ["serve", "main"]


def serve(
    *,
    host: str = "127.0.0.1",
    port: int = 8800,
    mcp_path: str = "/mcp",
    graceful_shutdown_timeout: int | None = 5,
    execution_capacity: int | None = None,
    store_path: str = "",
) -> None:
    """Serve ``erie.ask`` over Streamable HTTP in the foreground (blocking).

    Arguments are passed through to the public ERIE runner explicitly — an
    operator reading this function sees the whole configuration; nothing is
    read from the environment or an implicit file.
    """
    adapter = StoreRetrievalAdapter(
        load_evidence_store(store_path or None),
        assertions=load_assertions(store_path or None),
    )

    # Optional authentication belongs HERE (consumer-owned). Example shape —
    # do not embed real credentials; your deployment supplies the secret:
    #
    #   from mcp.server.auth.provider import TokenVerifier
    #   from mcp.server.auth.settings import AuthSettings
    #   run_http_server(
    #       adapter, ...,
    #       token_verifier=MyDeploymentVerifier(),   # your implementation
    #       auth=AuthSettings(...),
    #   )
    #
    # ERIE never defaults, loads, or logs a credential.

    run_http_server(
        adapter,
        host=host,  # loopback by explicit choice; exposure is a decision
        port=port,  # supervisor pins the port; 0 = OS-chosen (uvicorn logs it)
        mcp_path=mcp_path,  # must start with "/"; collision with health
        # paths fails construction loudly
        graceful_shutdown_timeout=graceful_shutdown_timeout,  # 5s bound by
        # default; None restores the SDK's unbounded wait (not recommended)
        execution_capacity=execution_capacity,  # execution
        # gate: excess erie.ask calls get the operational retry-later error
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="operator_service",
        description=(
            "Run ERIE's MCP service in the foreground (supervisor-friendly; "
            "no daemonizing, no self-restart)."
        ),
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help=(
            "bind address; the 127.0.0.1 default is the only supported "
            "mode without an authenticated boundary behind trusted TLS "
            "termination (docs/operations.md §7)"
        ),
    )
    parser.add_argument("--port", type=int, default=8800, help="TCP port")
    parser.add_argument("--mcp-path", default="/mcp", help="MCP endpoint path")
    parser.add_argument(
        "--graceful",
        type=int,
        default=5,
        help="graceful-shutdown bound in seconds (negative = unbounded)",
    )
    parser.add_argument(
        "--max-executions",
        type=int,
        default=0,
        help=(
            "max concurrent erie.ask executions (a positive integer opts in "
            "to ERIE admission; 0 = the default: pre-029 behavior, no ERIE "
            "gate, dispatch-framework queueing unchanged)"
        ),
    )
    parser.add_argument(
        "--store",
        default="",
        help="JSON evidence file (defaults to an empty in-memory store)",
    )
    args = parser.parse_args(argv)

    # CONSUMER-owned logging, not ERIE's: this handler exists only because
    # this script wears the consumer hat when run directly. If you import
    # ``serve`` into your own wrapper, configure logging there yourself —
    # ERIE never calls logging.basicConfig and owns no destination.
    import logging

    logging.basicConfig(
        stream=sys.stdout,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    serve(
        host=args.host,
        port=args.port,
        mcp_path=args.mcp_path,
        graceful_shutdown_timeout=None if args.graceful < 0 else args.graceful,
        execution_capacity=None if args.max_executions == 0
        else args.max_executions,
        store_path=args.store,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
