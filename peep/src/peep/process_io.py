"""Shared subprocess I/O mechanics for PEEP execution adapters.

This module owns the mechanical concerns of running a subprocess and
safely collecting its output:

- explicit UTF-8 text decoding with lossy replacement
- non-blocking stdout/stderr collection via background reader threads
- independent stdout and stderr draining
- final output drain after process exit
- bounded process termination (terminate, then kill)
- process-exit race tolerance
- idempotent pipe closure

It does not interpret PEEP events, command boundaries, or session
semantics. Execution adapters remain responsible for meaning.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from typing import IO, Any

PROCESS_TERMINATE_TIMEOUT_SECONDS = 5.0

_READER_JOIN_TIMEOUT_SECONDS = PROCESS_TERMINATE_TIMEOUT_SECONDS


def _drain_queue(lines: queue.Queue[str]) -> list[str]:
    collected: list[str] = []
    while True:
        try:
            collected.append(lines.get_nowait())
        except queue.Empty:
            return collected


def _reader_loop(stream: IO[str] | None, out: queue.Queue[str]) -> None:
    if stream is None:
        return
    try:
        for line in stream:
            out.put(line)
    except (ValueError, OSError):
        pass


class ProcessIO(subprocess.Popen[str]):
    """A UTF-8 text subprocess with non-blocking output collection.

    Every PEEP execution adapter uses this for process I/O so that live
    polling never blocks on pipe reads and teardown is always bounded.
    """

    def __init__(self, args: Any, **kwargs: Any) -> None:
        super().__init__(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            **kwargs,
        )
        self._stdout_lines: queue.Queue[str] = queue.Queue()
        self._stderr_lines: queue.Queue[str] = queue.Queue()
        self._stdout_reader = threading.Thread(
            target=_reader_loop,
            args=(self.stdout, self._stdout_lines),
            name="peep-processio-stdout",
            daemon=True,
        )
        self._stderr_reader = threading.Thread(
            target=_reader_loop,
            args=(self.stderr, self._stderr_lines),
            name="peep-processio-stderr",
            daemon=True,
        )
        self._stdout_reader.start()
        self._stderr_reader.start()

    def write_stdin(self, data: str) -> None:
        stdin = self.stdin
        if stdin is None:
            raise RuntimeError("process stdin not available")
        stdin.write(data)
        stdin.flush()

    def read_stdout_lines(self) -> list[str]:
        """Return currently available stdout lines without blocking."""
        return _drain_queue(self._stdout_lines)

    def read_stderr_lines(self) -> list[str]:
        """Return currently available stderr lines without blocking."""
        return _drain_queue(self._stderr_lines)

    def read_final_output(self) -> tuple[list[str], list[str]]:
        """Drain remaining stdout and stderr after the process has exited.

        Reader threads reach end of stream once the process exits, so
        joining them guarantees no final output is lost.
        """
        self._stdout_reader.join(timeout=_READER_JOIN_TIMEOUT_SECONDS)
        self._stderr_reader.join(timeout=_READER_JOIN_TIMEOUT_SECONDS)
        stdout_lines = self.read_stdout_lines()
        stderr_lines = self.read_stderr_lines()
        self.close_pipes()
        return stdout_lines, stderr_lines

    def stop(self) -> int:
        """Terminate the process with bounded teardown and return exit code.

        Uses the existing exit code when the process already exited,
        otherwise terminates with a bounded wait and escalates to kill
        if it is still alive.
        """
        exit_code = self._safe_poll()
        if exit_code is None:
            self._safe_terminate()
            exit_code = self._bounded_wait()
        if exit_code is None:
            self._safe_kill()
            exit_code = self._bounded_wait()
        if exit_code is None:
            exit_code = self._safe_poll()
        self._stdout_reader.join(timeout=_READER_JOIN_TIMEOUT_SECONDS)
        self._stderr_reader.join(timeout=_READER_JOIN_TIMEOUT_SECONDS)
        self.close_pipes()
        return exit_code if exit_code is not None else -1

    def close_pipes(self) -> None:
        """Close owned stdin/stdout/stderr. Idempotent and safe to repeat."""
        for stream in (self.stdin, self.stdout, self.stderr):
            if stream is not None:
                try:
                    stream.close()
                except (OSError, ValueError):
                    pass

    def _safe_poll(self) -> int | None:
        try:
            return self.poll()
        except ProcessLookupError:
            return None

    def _safe_terminate(self) -> None:
        try:
            self.terminate()
        except ProcessLookupError:
            pass

    def _safe_kill(self) -> None:
        try:
            self.kill()
        except ProcessLookupError:
            pass

    def _bounded_wait(self) -> int | None:
        try:
            return self.wait(timeout=PROCESS_TERMINATE_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return None
        except ProcessLookupError:
            return None
