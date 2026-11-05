"""Run the Scribe bridge: PEEP's localhost door, plus the whole loop.

Usage, from the repo root::

    python3 -m scribe.run_bridge [--data data] [--port 8765]

One observed event fans out: PEEP stores it, RATTER logs it, the
engines run, Curator files it — all under the data dir. Ctrl-C
shuts down cleanly (exit-append: the shutdown itself is recorded).

The bridge binds 127.0.0.1 only. Nothing here listens on the
network, and nothing here sends anything anywhere.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from scribe.pipeline import ScribePipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Scribe bridge + loop")
    parser.add_argument("--data", default="data", help="data dir (default: data)")
    parser.add_argument("--port", type=int, default=8765, help="bridge port")
    args = parser.parse_args()

    pipeline = ScribePipeline(Path(args.data))
    print(f"Scribe up: KID {pipeline.resume.kid}")
    print(f"  PEEP events: {pipeline.resume.turns_total} turns in the engine record")
    print(f"  data dir: {Path(args.data).resolve()}")
    print(f"  bridge: http://127.0.0.1:{args.port}  (loopback only)")
    print("  demo: python3 -m http.server 8000, then open /demo/chat.html")
    server = pipeline.bridge.serve(port=args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down (exit-append)...")
    finally:
        pipeline.shutdown()
        server.shutdown()


if __name__ == "__main__":
    main()
