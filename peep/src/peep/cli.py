import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from peep.adapter import ExecutionAdapter
from peep.aider_adapter import AiderAdapter
from peep.amp_adapter import AmpAdapter
from peep.aws_adapter import AwsAdapter
from peep.azure_adapter import AzureAdapter
from peep.bash import BashAdapter
from peep.bridge import TOKEN_HEADER, serve_bridge
from peep.bridge_identity import load_bridge_identity
from peep.builder import BuilderSession
from peep.builders import (
    BUILDERS,
    BuilderDefinition,
    get_builder,
    is_builder_installed,
    load_preferred_builder,
    save_preferred_builder,
)
from peep.cargo_adapter import CargoAdapter
from peep.claude_code_adapter import ClaudeCodeAdapter
from peep.cmake_adapter import CMakeAdapter
from peep.cmd_adapter import CommandPromptAdapter
from peep.codex_adapter import CodexAdapter
from peep.command import PeepCommand
from peep.cursor_adapter import CursorAdapter
from peep.docker_adapter import DockerAdapter
from peep.docker_compose_adapter import DockerComposeAdapter
from peep.dotnet_adapter import DotnetAdapter
from peep.events import COMMAND_COMPLETED, OUTPUT_STDERR, OUTPUT_STDOUT, PeepEvent
from peep.factory import EventFactory
from peep.gcloud_adapter import GCloudAdapter
from peep.gemini_cli_adapter import GeminiCLIAdapter
from peep.git_adapter import GitAdapter
from peep.go_adapter import GoAdapter
from peep.gradle_adapter import GradleAdapter
from peep.helm_adapter import HelmAdapter
from peep.java_adapter import JavaAdapter
from peep.just_adapter import JustAdapter
from peep.kubectl_adapter import KubectlAdapter
from peep.make_adapter import MakeAdapter
from peep.maven_adapter import MavenAdapter
from peep.native_host import run_native_host
from peep.npm_adapter import NpmAdapter
from peep.opencode_adapter import OpenCodeAdapter
from peep.pip_adapter import PipAdapter
from peep.pnpm_adapter import PnpmAdapter
from peep.podman_adapter import PodmanAdapter
from peep.powershell import PowerShellAdapter
from peep.python_adapter import PythonAdapter
from peep.replay import EventReplay
from peep.session import SESSION_STATE_CREATED, PeepSession
from peep.ssh_adapter import SSHAdapter
from peep.store import EventStore
from peep.subscription import EventSubscription
from peep.task_adapter import TaskAdapter
from peep.uv_adapter import UvAdapter
from peep.vercel_adapter import VercelAdapter
from peep.vscode_terminal import VSCodeTerminalAdapter
from peep.watch import EventWatch
from peep.wrangler_adapter import WranglerAdapter
from peep.yarn_adapter import YarnAdapter

AdapterConstructor = Callable[[PeepSession, EventFactory], ExecutionAdapter]

ADAPTERS: dict[str, AdapterConstructor] = {
    "powershell": PowerShellAdapter,
    "bash": BashAdapter,
    "cmd": CommandPromptAdapter,
    "python": PythonAdapter,
    "git": GitAdapter,
    "docker": DockerAdapter,
    "opencode": OpenCodeAdapter,
    "ssh": SSHAdapter,
    "vscode": VSCodeTerminalAdapter,
    "claude": ClaudeCodeAdapter,
    "codex": CodexAdapter,
    "gemini": GeminiCLIAdapter,
    "cursor": CursorAdapter,
    "aider": AiderAdapter,
    "amp": AmpAdapter,
    "npm": NpmAdapter,
    "pnpm": PnpmAdapter,
    "yarn": YarnAdapter,
    "pip": PipAdapter,
    "uv": UvAdapter,
    "cargo": CargoAdapter,
    "make": MakeAdapter,
    "cmake": CMakeAdapter,
    "just": JustAdapter,
    "task": TaskAdapter,
    "go": GoAdapter,
    "dotnet": DotnetAdapter,
    "java": JavaAdapter,
    "maven": MavenAdapter,
    "gradle": GradleAdapter,
    "kubectl": KubectlAdapter,
    "helm": HelmAdapter,
    "podman": PodmanAdapter,
    "docker-compose": DockerComposeAdapter,
    "aws": AwsAdapter,
    "az": AzureAdapter,
    "gcloud": GCloudAdapter,
    "wrangler": WranglerAdapter,
    "vercel": VercelAdapter,
}

WATCH_IDLE_SLEEP_SECONDS = 0.1

_ADAPTER_ORDER = [
    "powershell",
    "bash",
    "cmd",
    "python",
    "git",
    "docker",
    "opencode",
    "ssh",
    "vscode",
    "claude",
    "codex",
    "gemini",
    "cursor",
    "aider",
    "amp",
    "npm",
    "pnpm",
    "yarn",
    "pip",
    "uv",
    "cargo",
    "make",
    "cmake",
    "just",
    "task",
    "go",
    "dotnet",
    "java",
    "maven",
    "gradle",
    "kubectl",
    "helm",
    "podman",
    "docker-compose",
    "aws",
    "az",
    "gcloud",
    "wrangler",
    "vercel",
]


def _create_session() -> tuple[PeepSession, EventStore]:
    session_id = str(uuid4())
    session = PeepSession(
        session_id=session_id,
        created_at=datetime.now(UTC),
        last_activity_at=datetime.now(UTC),
        state=SESSION_STATE_CREATED,
    )
    store = EventStore(Path(".peep") / f"{session_id}.db")
    return session, store


def _open_store(session_id: str) -> EventStore:
    return EventStore(Path(".peep") / f"{session_id}.db")


def _event_json(event: PeepEvent) -> str:
    data = asdict(event)
    data["occurred_at"] = event.occurred_at.isoformat()
    return json.dumps(data)


def _persist_event(
    store: EventStore,
    event: PeepEvent,
) -> None:
    store.append_event(event)


def _cmd_adapters(_args: argparse.Namespace) -> int:
    for name in _ADAPTER_ORDER:
        print(name)
    return 0


def _cmd_session_new(_args: argparse.Namespace) -> int:
    session, store = _create_session()
    store.close()
    print(session.session_id)
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    adapter_cls = ADAPTERS.get(args.adapter)
    if adapter_cls is None:
        print(f"unknown adapter: {args.adapter}", file=sys.stderr)
        return 1
    session, store = _create_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type=args.adapter,
        source_id=f"{args.adapter}-session",
    )
    adapter = adapter_cls(session, factory)
    command = PeepCommand(
        command_id=str(uuid4()),
        session_id=session.session_id,
        command_text=args.command,
        created_at=datetime.now(UTC),
        state="created",
    )
    exit_code = 0
    completed = False
    try:
        adapter.start()
        try:
            adapter.submit(command)
            while not completed:
                for event in adapter.poll():
                    _persist_event(store, event)
                    if event.event_type == OUTPUT_STDOUT:
                        sys.stdout.write(event.payload["text"])
                        sys.stdout.flush()
                    elif event.event_type == OUTPUT_STDERR:
                        sys.stderr.write(event.payload["text"])
                        sys.stderr.flush()
                    elif event.event_type == COMMAND_COMPLETED:
                        exit_code = int(event.payload["exit_code"])
                        completed = True
                if not completed and not adapter.is_running():
                    raise RuntimeError(
                        "adapter terminated before command completion"
                    )
        finally:
            adapter.stop()
            for event in adapter.poll():
                _persist_event(store, event)
    finally:
        store.close()
    return exit_code


def _cmd_builders(_args: argparse.Namespace) -> int:
    for builder in BUILDERS:
        status = (
            "installed"
            if is_builder_installed(builder)
            else "not installed"
        )
        print(f"{builder.name}\t{status}")
    return 0


def _cmd_builder_get(_args: argparse.Namespace) -> int:
    try:
        builder = load_preferred_builder()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if builder is None:
        print("no preferred builder configured", file=sys.stderr)
        return 1
    print(builder.name)
    return 0


def _cmd_builder_set(args: argparse.Namespace) -> int:
    try:
        get_builder(args.builder_name)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    save_preferred_builder(args.builder_name)
    print(args.builder_name)
    return 0


def _cmd_bridge(args: argparse.Namespace) -> int:
    serve_bridge(token=args.token, port=args.port)
    return 0


def _cmd_bridge_pair(_args: argparse.Namespace) -> int:
    identity = load_bridge_identity()
    if identity is None:
        print("bridge identity not configured", file=sys.stderr)
        return 1
    request = Request(
        "http://127.0.0.1:8765/pair/start",
        method="POST",
        data=b"",
        headers={TOKEN_HEADER: identity.token},
    )
    body = b""
    try:
        with urlopen(request) as response:
            if response.status != 200:
                print(
                    "PEEP bridge rejected the pairing request",
                    file=sys.stderr,
                )
                return 1
            body = response.read()
    except HTTPError:
        print("PEEP bridge rejected the pairing request", file=sys.stderr)
        return 1
    except Exception:
        print("PEEP bridge unavailable", file=sys.stderr)
        return 1
    try:
        payload = json.loads(body.decode("utf-8"))
    except Exception:
        print("PEEP bridge rejected the pairing request", file=sys.stderr)
        return 1
    if not isinstance(payload, dict) or "pairing_code" not in payload:
        print("PEEP bridge rejected the pairing request", file=sys.stderr)
        return 1
    print(payload["pairing_code"])
    return 0


def _cmd_native_host(_args: argparse.Namespace) -> int:
    return run_native_host()


def _run_builder_contract(
    adapter_cls: AdapterConstructor, name: str, contract: str
) -> int:
    session, store = _create_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type=name,
        source_id=f"{name}-session",
    )
    adapter = adapter_cls(session, factory)
    builder_session = BuilderSession(
        adapter,
        event_sink=store.append_event,
    )
    try:
        result = builder_session.run_text(contract)
    finally:
        store.close()
    return result.exit_code


def _run_builder_file(
    adapter_cls: AdapterConstructor, name: str, path: Path
) -> int:
    session, store = _create_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type=name,
        source_id=f"{name}-session",
    )
    adapter = adapter_cls(session, factory)
    builder_session = BuilderSession(
        adapter,
        event_sink=store.append_event,
    )
    try:
        result = builder_session.run_file(path)
    finally:
        store.close()
    return result.exit_code


def _read_stdin() -> tuple[str | None, str | None]:
    data = sys.stdin.buffer.read()
    try:
        return data.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        return None, str(exc)


def _cmd_build(args: argparse.Namespace) -> int:
    if getattr(args, "adapter", None) is not None:
        adapter_cls = ADAPTERS.get(args.adapter)
        if adapter_cls is None:
            print(f"unknown adapter: {args.adapter}", file=sys.stderr)
            return 1
        path = Path(args.file)
        if not path.exists():
            print(f"file not found: {args.file}", file=sys.stderr)
            return 1
        return _run_builder_file(adapter_cls, args.adapter, path)

    builder = _resolve_builder(args)
    if isinstance(builder, int):
        return builder
    if getattr(args, "stdin", False):
        contract, error = _read_stdin()
        if error is not None:
            print(error, file=sys.stderr)
            return 1
        return _run_builder_contract(
            cast(AdapterConstructor, builder.adapter_type),
            builder.name,
            contract or "",
        )
    path = Path(args.contract)
    try:
        if not path.exists() or not path.is_file():
            raise OSError(f"contract not found: {args.contract}")
        with path.open("r", encoding="utf-8") as handle:
            handle.read()
    except OSError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return _run_builder_file(
        cast(AdapterConstructor, builder.adapter_type), builder.name, path
    )


def _resolve_builder(args: argparse.Namespace) -> BuilderDefinition | int:
    if getattr(args, "builder", None) is not None:
        try:
            return get_builder(args.builder)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    try:
        builder = load_preferred_builder()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if builder is None:
        print(
            "no builder selected; use --builder or peep builder set",
            file=sys.stderr,
        )
        return 2
    if not is_builder_installed(builder):
        print(f"builder not installed: {builder.name}", file=sys.stderr)
        return 1
    return builder


def _print_build_result_contract(
    adapter_cls: AdapterConstructor, name: str, contract: str
) -> int:
    session, store = _create_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type=name,
        source_id=f"{name}-session",
    )
    adapter = adapter_cls(session, factory)
    builder_session = BuilderSession(
        adapter,
        event_sink=store.append_event,
    )
    try:
        result = builder_session.run_text(contract)
    finally:
        store.close()
    print(
        json.dumps(
            {
                "completed": result.completed,
                "blocked": result.blocked,
                "exit_code": result.exit_code,
            },
            separators=(",", ":"),
        )
    )
    return 0


def _print_build_result_file(
    adapter_cls: AdapterConstructor, name: str, path: Path
) -> int:
    session, store = _create_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type=name,
        source_id=f"{name}-session",
    )
    adapter = adapter_cls(session, factory)
    builder_session = BuilderSession(
        adapter,
        event_sink=store.append_event,
    )
    try:
        result = builder_session.run_file(path)
    finally:
        store.close()
    print(
        json.dumps(
            {
                "completed": result.completed,
                "blocked": result.blocked,
                "exit_code": result.exit_code,
            },
            separators=(",", ":"),
        )
    )
    return 0


def _cmd_build_result(args: argparse.Namespace) -> int:
    if getattr(args, "adapter", None) is not None:
        adapter_cls = ADAPTERS.get(args.adapter)
        if adapter_cls is None:
            print(f"unknown adapter: {args.adapter}", file=sys.stderr)
            return 1
        path = Path(args.file)
        if not path.exists():
            print(f"file not found: {args.file}", file=sys.stderr)
            return 1
        return _print_build_result_file(adapter_cls, args.adapter, path)

    builder = _resolve_builder(args)
    if isinstance(builder, int):
        return builder
    if getattr(args, "stdin", False):
        contract, error = _read_stdin()
        if error is not None:
            print(error, file=sys.stderr)
            return 1
        return _print_build_result_contract(
            cast(AdapterConstructor, builder.adapter_type),
            builder.name,
            contract or "",
        )
    path = Path(args.contract)
    try:
        if not path.exists() or not path.is_file():
            raise OSError(f"contract not found: {args.contract}")
        with path.open("r", encoding="utf-8") as handle:
            handle.read()
    except OSError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return _print_build_result_file(
        cast(AdapterConstructor, builder.adapter_type), builder.name, path
    )


def _cmd_replay(args: argparse.Namespace) -> int:
    store = _open_store(args.session)
    replay = EventReplay(store)
    for event in replay.events():
        print(_event_json(event))
    store.close()
    return 0


def _cmd_watch(args: argparse.Namespace) -> int:
    store = _open_store(args.session)
    watch = EventWatch(EventSubscription(store))
    try:
        while True:
            delivered = watch.run(lambda event: print(_event_json(event)))
            if delivered == 0:
                time.sleep(WATCH_IDLE_SLEEP_SECONDS)
    except KeyboardInterrupt:
        pass
    finally:
        store.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="peep")
    subparsers = parser.add_subparsers(dest="cmd", required=True)


    subparsers.add_parser("adapters", help="list available adapters")
    subparsers.add_parser("builders", help="list available builders")

    session_parser = subparsers.add_parser("session", help="session operations")
    session_sub = session_parser.add_subparsers(dest="session_command", required=True)
    session_sub.add_parser("new", help="create a new session")

    builder_parser = subparsers.add_parser("builder", help="builder preference")
    builder_sub = builder_parser.add_subparsers(dest="builder_command", required=True)
    builder_sub.add_parser("get", help="show the preferred builder")
    builder_set = builder_sub.add_parser("set", help="set the preferred builder")
    builder_set.add_argument("builder_name")

    run_parser = subparsers.add_parser("run", help="run a command")
    run_parser.add_argument("--adapter", required=True)
    run_parser.add_argument("--command", required=True)

    build_parser = subparsers.add_parser("build", help="build a contract file")
    build_parser.add_argument("contract", nargs="?")
    build_parser.add_argument("--builder")
    build_parser.add_argument("--adapter")
    build_parser.add_argument("--file")
    build_parser.add_argument("--stdin", action="store_true")

    build_result_parser = subparsers.add_parser(
        "build-result", help="build a contract file and print the result"
    )
    build_result_parser.add_argument("contract", nargs="?")
    build_result_parser.add_argument("--builder")
    build_result_parser.add_argument("--adapter")
    build_result_parser.add_argument("--file")
    build_result_parser.add_argument("--stdin", action="store_true")

    replay_parser = subparsers.add_parser("replay", help="replay events")
    replay_parser.add_argument("--session", required=True)

    watch_parser = subparsers.add_parser("watch", help="watch live events")
    watch_parser.add_argument("--session", required=True)

    bridge_parser = subparsers.add_parser(
        "bridge", help="serve the local bridge"
    )
    bridge_parser.add_argument("--token")
    bridge_parser.add_argument("--port", type=int, default=8765)
    bridge_sub = bridge_parser.add_subparsers(dest="bridge_command")
    bridge_sub.add_parser("pair", help="start browser pairing")

    subparsers.add_parser(
        "native-host", help="run the Chrome Native Messaging host"
    )

    args = parser.parse_args(argv)

    if args.cmd == "adapters":
        return _cmd_adapters(args)
    if args.cmd == "builders":
        return _cmd_builders(args)
    if args.cmd == "session":
        if args.session_command == "new":
            return _cmd_session_new(args)
        return 1
    if args.cmd == "builder":
        if args.builder_command == "get":
            return _cmd_builder_get(args)
        if args.builder_command == "set":
            return _cmd_builder_set(args)
        return 1
    if args.cmd == "run":
        return _cmd_run(args)
    if args.cmd == "build":
        return _cmd_build(args)
    if args.cmd == "build-result":
        return _cmd_build_result(args)
    if args.cmd == "replay":
        return _cmd_replay(args)
    if args.cmd == "watch":
        return _cmd_watch(args)
    if args.cmd == "bridge":
        if args.bridge_command == "pair":
            return _cmd_bridge_pair(args)
        return _cmd_bridge(args)
    if args.cmd == "native-host":
        return _cmd_native_host(args)
    return 1
