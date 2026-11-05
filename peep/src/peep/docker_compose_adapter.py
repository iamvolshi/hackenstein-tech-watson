from __future__ import annotations

import base64
import json
import os
import shlex
import shutil

from peep.boundary import (
    CommandEndBoundary,
    CommandStartBoundary,
    decode_command_end,
    decode_command_start,
    encode_command_end_prefix,
    encode_command_start,
)
from peep.command import PeepCommand, validate_command
from peep.events import (
    COMMAND_COMPLETED,
    COMMAND_OBSERVED,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PROCESS_EXITED,
    PROCESS_STARTED,
    SESSION_ENDED,
    SESSION_STARTED,
    PeepEvent,
)
from peep.factory import EventFactory
from peep.process_io import ProcessIO
from peep.session import PeepSession

_DOCKER_COMPOSE_WORKER = r"""
import base64
import json
import shlex
import sys

sys.path.insert(0, sys.argv[1])
import tool_worker

docker_executable = sys.argv[2]

for packet_line in sys.stdin:
    packet_text = packet_line.rstrip("\n")
    if not packet_text:
        continue
    packet_bytes = base64.b64decode(packet_text)
    packet = json.loads(packet_bytes.decode("utf-8"))
    start_marker = packet["start_marker"]
    end_marker_base = packet["end_marker_base"]
    command_text = packet["command_text"]

    print(start_marker, flush=True)
    arguments = shlex.split(command_text, posix=True)
    exit_code = 1
    try:
        exit_code = tool_worker.run_tool_command(
            [docker_executable, "compose", *arguments]
        )
    except Exception:
        exit_code = 1
    finally:
        print(end_marker_base + ":" + str(exit_code), flush=True)
"""


class DockerComposeAdapter:
    def __init__(
        self,
        session: PeepSession,
        event_factory: EventFactory,
    ) -> None:
        if event_factory.session_id != session.session_id:
            raise ValueError(
                "event factory session does not match adapter session"
            )
        self.session = session
        self.event_factory = event_factory
        self.process: ProcessIO | None = None
        self._stdout_buffer: list[str] = []
        self._stderr_buffer: list[str] = []
        self._pending_commands: dict[str, PeepCommand] = {}
        self._lifecycle_events: list[PeepEvent] = []
        self._session_started = False

    def start(self) -> None:
        if self.process is not None or self._session_started:
            raise RuntimeError("adapter already running")
        docker_executable = shutil.which("docker")
        if docker_executable is None:
            raise FileNotFoundError("Docker executable not found")
        python_executable = shutil.which("python3") or shutil.which("python")
        if python_executable is None:
            raise FileNotFoundError("Python executable not found")
        process = ProcessIO(
            [
                python_executable,
                "-u",
                "-c",
                _DOCKER_COMPOSE_WORKER,
                os.path.dirname(__file__),
                docker_executable,
            ],
            shell=False,
        )
        try:
            session_event = self.event_factory.create(
                SESSION_STARTED,
                payload={"session_id": self.session.session_id},
            )
            process_event = self.event_factory.create(
                PROCESS_STARTED,
                payload={"process_id": process.pid},
            )
        except BaseException:
            process.stop()
            raise
        self.process = process
        self._session_started = True
        self._lifecycle_events.append(session_event)
        self._lifecycle_events.append(process_event)

    def stop(self) -> None:
        process = self.process
        if process is None:
            self._pending_commands.clear()
            if not self._session_started:
                return
            event = self.event_factory.create(
                SESSION_ENDED,
                payload={"session_id": self.session.session_id},
            )
            self._lifecycle_events.append(event)
            self._session_started = False
            return
        process_id = process.pid
        exit_code = process.stop()
        exit_event = self.event_factory.create(
            PROCESS_EXITED,
            payload={
                "process_id": process_id,
                "exit_code": exit_code,
            },
        )
        session_event = self.event_factory.create(
            SESSION_ENDED,
            payload={"session_id": self.session.session_id},
        )
        self._lifecycle_events.append(exit_event)
        self._lifecycle_events.append(session_event)
        self.process = None
        self._pending_commands.clear()
        self._session_started = False

    def is_running(self) -> bool:
        process = self.process
        if process is None:
            return False
        return process.poll() is None

    def submit(self, command: PeepCommand) -> None:
        process = self.process
        if process is None or process.poll() is not None:
            raise RuntimeError("adapter not running")
        if process.stdin is None:
            raise RuntimeError("adapter not running")
        validate_command(command)
        if command.session_id != self.session.session_id:
            raise ValueError("command session does not match adapter session")
        arguments = shlex.split(command.command_text, posix=True)
        if arguments and arguments[0] in ("docker", "docker-compose", "compose"):
            raise ValueError("command_text must omit the docker compose executable")
        if command.command_id in self._pending_commands:
            raise RuntimeError("command already pending")
        packet_line = self._build_packet_line(command)
        self._pending_commands[command.command_id] = command
        try:
            process.write_stdin(packet_line)
        except BaseException:
            self._pending_commands.pop(command.command_id, None)
            raise

    @staticmethod
    def _build_packet_line(command: PeepCommand) -> str:
        start_marker = encode_command_start(command.command_id)
        end_marker_base = encode_command_end_prefix(command.command_id)
        packet = {
            "start_marker": start_marker,
            "end_marker_base": end_marker_base,
            "command_text": command.command_text,
        }
        json_text = json.dumps(
            packet,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        encoded = base64.b64encode(json_text.encode("utf-8")).decode("ascii")
        return f"{encoded}\n"

    def read_stdout(self) -> list[str]:
        lines = list(self._stdout_buffer)
        self._stdout_buffer.clear()
        return lines

    def read_stderr(self) -> list[str]:
        lines = list(self._stderr_buffer)
        self._stderr_buffer.clear()
        return lines

    def poll(self) -> list[PeepEvent]:
        lifecycle_events = list(self._lifecycle_events)
        self._lifecycle_events.clear()
        events = list(lifecycle_events)
        process = self.process
        try:
            if process is not None:
                exit_code = process.poll()
                if exit_code is None:
                    for line in process.read_stdout_lines():
                        events.extend(self._handle_stdout_line(line))
                    self._handle_stderr_lines(
                        process.read_stderr_lines(), events
                    )
                else:
                    process_id = process.pid
                    stdout_lines, stderr_lines = process.read_final_output()
                    for line in stdout_lines:
                        events.extend(self._handle_stdout_line(line))
                    self._handle_stderr_lines(stderr_lines, events)
                    exit_event = self.event_factory.create(
                        PROCESS_EXITED,
                        payload={
                            "process_id": process_id,
                            "exit_code": exit_code,
                        },
                    )
                    events.append(exit_event)
                    if self._session_started:
                        session_event = self.event_factory.create(
                            SESSION_ENDED,
                            payload={"session_id": self.session.session_id},
                        )
                        events.append(session_event)
                        self._session_started = False
                    self.process = None
                    self._pending_commands.clear()
        except BaseException:
            self._lifecycle_events[:0] = lifecycle_events
            raise
        return events

    def _handle_stderr_lines(
        self, lines: list[str], events: list[PeepEvent]
    ) -> None:
        self._stderr_buffer.extend(lines)
        for line in lines:
            events.append(
                self.event_factory.create(OUTPUT_STDERR, payload={"text": line})
            )

    def _handle_stdout_line(self, line: str) -> list[PeepEvent]:
        start_boundary = decode_command_start(line)
        if start_boundary is not None:
            return self._handle_start_boundary(start_boundary)
        end_boundary = decode_command_end(line)
        if end_boundary is not None:
            return self._handle_end_boundary(end_boundary)
        self._stdout_buffer.append(line)
        return [
            self.event_factory.create(OUTPUT_STDOUT, payload={"text": line})
        ]

    def _handle_start_boundary(
        self, boundary: CommandStartBoundary
    ) -> list[PeepEvent]:
        command = self._pending_commands.get(boundary.command_id)
        if command is None:
            raise RuntimeError("unknown command boundary")
        return [
            self.event_factory.create(
                COMMAND_OBSERVED,
                payload={
                    "command_id": command.command_id,
                    "command_text": command.command_text,
                },
            )
        ]

    def _handle_end_boundary(self, boundary: CommandEndBoundary) -> list[PeepEvent]:
        command = self._pending_commands.get(boundary.command_id)
        if command is None:
            raise RuntimeError("unknown command boundary")
        event = self.event_factory.create(
            COMMAND_COMPLETED,
            payload={
                "command_id": command.command_id,
                "exit_code": boundary.exit_code,
            },
        )
        self._pending_commands.pop(command.command_id, None)
        return [event]


__all__ = ["DockerComposeAdapter"]
