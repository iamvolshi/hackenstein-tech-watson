"""Run the Scribe interface: the one local browser page.

Usage, from the repo root::

    python3 -m scribe.run_interface [--data data] [--port 8766]

One conversation, one screen: Darren talks, the whole machine
answers through that one place. The page is served on
127.0.0.1 only. Nothing here listens on the network, and
nothing here sends anything anywhere.

The bridge (``python3 -m scribe.run_bridge``) still serves
observations on 127.0.0.1:8765 — the interface is the place
you talk; the bridge is the door the browser observer knocks
on. Ctrl-C shuts down cleanly (exit-append: the shutdown
itself is recorded).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from scribe.interface import ScribeInterface
from scribe.interface_server import serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Scribe one interface")
    parser.add_argument("--data", default="data", help="data dir (default: data)")
    parser.add_argument("--port", type=int, default=8766, help="interface port")
    args = parser.parse_args()

    interface = ScribeInterface(Path(args.data))
    print(f"Scribe interface up: KID {interface.pipeline.resume.kid}")
    print(f"  data dir: {Path(args.data).resolve()}")
    print(f"  page: http://127.0.0.1:{args.port}/  (loopback only)")
    print("  bridge: python3 -m scribe.run_bridge  (127.0.0.1:8765)")
    server = serve(interface, port=args.port)
    try:
        import time

        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\nShutting down (exit-append)...")
    finally:
        server.shutdown()
        server.server_close()
        interface.pipeline.shutdown()


if __name__ == "__main__":
    main()
