from __future__ import annotations

import io
import queue
import sys
import time
from typing import Any

import pytest

from peep.process_io import (
    PROCESS_TERMINATE_TIMEOUT_SECONDS,
    ProcessIO,
    _drain_queue,
    _reader_loop,
)


def _run_process(script: str) -> ProcessIO:
    return ProcessIO([sys.executable, "-u", "-c", script], shell=False)


def _pump(proc: ProcessIO, collected: list[str]) -> list[str]:
    collected.extend(proc.read_stdout_lines())
    return collected


def _wait_for_line(
    proc: ProcessIO, collected: list[str], needle: str, timeout: float = 5.0
) -> None:
    deadline = time.monotonic() + timeout
    while needle not in collected:
        if time.monotonic() >= deadline:
            raise AssertionError(
                f"line {needle!r} not collected, got {collected!r}"
            )
        _pump(proc, collected)
        time.sleep(0.02)


def test_stdout_lines_collected_nonblocking() -> None:
    proc = _run_process(
        "import time\nprint('first')\ntime.sleep(0.3)\nprint('second')\n"
    )
    collected: list[str] = []
    _wait_for_line(proc, collected, "first\n")
    assert collected == ["first\n"]
    proc.stop()


def test_stderr_lines_collected_independently() -> None:
    proc = _run_process(
        "import sys, time\nprint('out', file=sys.stdout)\n"
        "print('err', file=sys.stderr)\ntime.sleep(0.2)\n"
    )
    collected: list[str] = []
    deadline = time.monotonic() + 5.0
    while "err\n" not in collected:
        if time.monotonic() >= deadline:
            raise AssertionError(f"stderr line not collected: {collected!r}")
        collected.extend(proc.read_stderr_lines())
        time.sleep(0.02)
    proc.stop()


def test_text_mode_decodes_utf8() -> None:
    proc = _run_process(
        "import sys\n"
        "sys.stdout.buffer.write('h\u00e9llo\u4e2d\u6587\\n'.encode('utf-8'))\n"
    )
    stdout, stderr = proc.read_final_output()
    assert stdout == ["h\u00e9llo\u4e2d\u6587\n"]


def test_invalid_bytes_replaced_lossy() -> None:
    proc = _run_process("import sys\nsys.stdout.buffer.write(b'\\xff\\n')\n")
    stdout, stderr = proc.read_final_output()
    assert stdout == ["\ufffd\n"]


def test_read_final_output_drains_both_streams() -> None:
    proc = _run_process(
        "import sys\nprint('out1')\nprint('err1', file=sys.stderr)\n"
    )
    stdout, stderr = proc.read_final_output()
    assert stdout == ["out1\n"]
    assert stderr == ["err1\n"]
    assert proc.wait(timeout=5.0) == 0


def test_write_stdin_writes_and_flushes() -> None:
    proc = _run_process("import sys\nprint(sys.stdin.readline(), end='')\n")
    proc.write_stdin("ping\n")
    stdout, stderr = proc.read_final_output()
    assert stdout == ["ping\n"]
    assert stderr == []


def test_stop_terminates_running_process() -> None:
    proc = _run_process("import time\ntime.sleep(30)\n")
    assert proc.poll() is None
    started = time.monotonic()
    code = proc.stop()
    elapsed = time.monotonic() - started
    assert elapsed < PROCESS_TERMINATE_TIMEOUT_SECONDS * 2
    assert proc.poll() is not None
    assert code is not None


def test_stop_returns_exit_code_for_exited_process() -> None:
    proc = _run_process("import sys\nsys.exit(3)\n")
    proc.wait()
    assert proc.stop() == 3


def test_stop_escalates_to_kill(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = _run_process("print('x')\n")
    wait_calls = 0
    killed = 0

    def fake_bounded_wait(*_args: Any, **_kwargs: Any) -> int | None:
        nonlocal wait_calls
        wait_calls += 1
        if wait_calls == 1:
            return None
        return -9

    def fake_kill() -> None:
        nonlocal killed
        killed += 1

    monkeypatch.setattr(proc, "_safe_poll", lambda: None)
    monkeypatch.setattr(proc, "_safe_terminate", lambda: None)
    monkeypatch.setattr(proc, "_bounded_wait", fake_bounded_wait)
    monkeypatch.setattr(proc, "_safe_kill", fake_kill)

    assert proc.stop() == -9
    assert killed == 1
    assert wait_calls == 2


def test_stop_returns_minus_one_when_unobtainable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proc = _run_process("print('x')\n")
    monkeypatch.setattr(proc, "_safe_poll", lambda: None)
    monkeypatch.setattr(proc, "_safe_terminate", lambda: None)
    monkeypatch.setattr(proc, "_bounded_wait", lambda: None)
    monkeypatch.setattr(proc, "_safe_kill", lambda: None)
    assert proc.stop() == -1


def test_close_pipes_is_idempotent() -> None:
    proc = _run_process("print('x')\n")
    proc.read_final_output()
    proc.close_pipes()
    proc.close_pipes()


def test_constructor_forces_text_mode() -> None:
    with pytest.raises(TypeError):
        ProcessIO([sys.executable, "-c", "pass"], text=False)


def test_drain_queue_empty() -> None:
    lines: queue.Queue[str] = queue.Queue()
    assert _drain_queue(lines) == []


def test_drain_queue_returns_queued_lines() -> None:
    lines: queue.Queue[str] = queue.Queue()
    lines.put("a\n")
    lines.put("b\n")
    assert _drain_queue(lines) == ["a\n", "b\n"]
    assert _drain_queue(lines) == []


def test_reader_loop_ignores_none_stream() -> None:
    lines: queue.Queue[str] = queue.Queue()
    _reader_loop(None, lines)
    assert lines.empty()


def test_reader_loop_collects_lines() -> None:
    lines: queue.Queue[str] = queue.Queue()
    _reader_loop(io.StringIO("a\nb\n"), lines)
    assert _drain_queue(lines) == ["a\n", "b\n"]


def test_reader_loop_swallows_value_error() -> None:
    lines: queue.Queue[str] = queue.Queue()
    stream = io.StringIO("a\n")
    stream.close()
    _reader_loop(stream, lines)
    assert lines.empty()
