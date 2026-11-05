from __future__ import annotations

import base64
import hashlib
import os
import shutil
from pathlib import Path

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

PEEP_CMD_TEMP_DIR = Path(r"D:\ARCHETemp\PEEP")
PEEP_CMD_PROMPT = "[PEEP]"


class CommandPromptAdapter:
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
        executable = shutil.which("cmd.exe")
        if executable is None:
            raise FileNotFoundError("Command Prompt executable not found")
        env = os.environ.copy()
        env["PROMPT"] = PEEP_CMD_PROMPT
        process = ProcessIO(
            [executable, "/D", "/Q", "/K"],
            shell=False,
            env=env,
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
            self._cleanup_pending_command_files()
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
        self._cleanup_pending_command_files()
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
        if command.command_id in self._pending_commands:
            raise RuntimeError("command already pending")
        wrapper = self._build_wrapper(command)
        command_path = self._command_file_path(command.command_text)
        self._pending_commands[command.command_id] = command
        try:
            command_path.parent.mkdir(parents=True, exist_ok=True)
            command_path.write_bytes(command.command_text.encode("utf-8"))
        except BaseException:
            self._pending_commands.pop(command.command_id, None)
            self._cleanup_command_file(command)
            raise
        try:
            process.write_stdin(wrapper)
        except BaseException:
            self._pending_commands.pop(command.command_id, None)
            self._cleanup_command_file(command)
            raise

    @staticmethod
    def _command_file_path(command_text: str) -> Path:
        encoded = base64.b64encode(command_text.encode("utf-8")).decode("ascii")
        token = hashlib.sha256(encoded.encode("ascii")).hexdigest()
        return PEEP_CMD_TEMP_DIR / f"peep-{token}.cmd"

    @staticmethod
    def _cleanup_command_file(command: PeepCommand) -> None:
        try:
            CommandPromptAdapter._command_file_path(
                command.command_text
            ).unlink(missing_ok=True)
        except OSError:
            pass

    def _cleanup_pending_command_files(self) -> None:
        for command in self._pending_commands.values():
            self._cleanup_command_file(command)

    @staticmethod
    def _build_wrapper(command: PeepCommand) -> str:
        start_marker = encode_command_start(command.command_id)
        end_marker_base = encode_command_end_prefix(command.command_id)
        encoded_text = base64.b64encode(
            command.command_text.encode("utf-8")
        ).decode("ascii")
        cmd_path = CommandPromptAdapter._command_file_path(command.command_text)
        wrapper = (
            f"echo {start_marker}\n"
            f"set \"__peep_cmd={encoded_text}\"\n"
            f"call \"{cmd_path}\"\n"
            f"echo {end_marker_base}:%errorlevel%\n"
        )
        return wrapper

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
                    self._cleanup_pending_command_files()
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

    @staticmethod
    def _strip_prompt_prefix(line: str) -> str:
        if line.startswith(PEEP_CMD_PROMPT):
            return line[len(PEEP_CMD_PROMPT) :]
        return line

    def _handle_stdout_line(self, line: str) -> list[PeepEvent]:
        cleaned = self._strip_prompt_prefix(line)
        start_boundary = decode_command_start(cleaned)
        if start_boundary is not None:
            return self._handle_start_boundary(start_boundary)
        end_boundary = decode_command_end(cleaned)
        if end_boundary is not None:
            return self._handle_end_boundary(end_boundary)
        self._stdout_buffer.append(cleaned)
        return [
            self.event_factory.create(OUTPUT_STDOUT, payload={"text": cleaned})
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
        self._cleanup_command_file(command)
        return [event]


__all__ = ["CommandPromptAdapter"]
