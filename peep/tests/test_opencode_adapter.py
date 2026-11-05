from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import peep.tool_worker
from peep.boundary import encode_command_end, encode_command_end_prefix, encode_command_start
from peep.command import PeepCommand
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
from peep.opencode_adapter import _OPENCODE_WORKER, OpenCodeAdapter
from peep.session import SESSION_STATE_CREATED, PeepSession

_PACKAGE_DIR = os.path.dirname(peep.tool_worker.__file__)


class _FakeStdin:
    def __init__(
        self,
        fail_on_write: bool = False,
        fail_on_flush: bool = False,
    ) -> None:
        self.written: list[str] = []
        self.flushed = False
        self.flush_count = 0
        self._fail_on_write = fail_on_write
        self._fail_on_flush = fail_on_flush

    def write(self, text: str) -> int:
        if self._fail_on_write:
            raise OSError("write failed")
        self.written.append(text)
        return len(text)

    def flush(self) -> None:
        self.flush_count += 1
        if self._fail_on_flush:
            raise OSError("flush failed")
        self.flushed = True


class _FakeStream:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines
        self._index = 0

    def readline(self) -> str:
        if self._index >= len(self._lines):
            return ""
        line = self._lines[self._index]
        self._index += 1
        return line

    def read_available(self) -> list[str]:
        lines: list[str] = []
        while True:
            line = self.readline()
            if not line:
                break
            lines.append(line)
        return lines


class _FakeProcess:
    def __init__(
        self,
        running: bool = True,
        stdin: _FakeStdin | None = None,
        stdout: _FakeStream | None = None,
        stderr: _FakeStream | None = None,
        pid: int = 1234,
        exit_code: int | None = None,
        fail_on_terminate: bool = False,
        fail_on_wait: bool = False,
    ) -> None:
        self._running = running
        self.pid = pid
        self._exit_code = exit_code
        self._fail_on_terminate = fail_on_terminate
        self._fail_on_wait = fail_on_wait
        self.terminated = False
        self.waited = False
        self.popen_args: list[str] | None = None
        self.popen_kwargs: dict[str, Any] | None = None
        self.stdin = stdin
        self.stdout = stdout
        self.stderr = stderr

    def poll(self) -> int | None:
        if self._running:
            return None
        return 0 if self._exit_code is None else self._exit_code

    def terminate(self) -> None:
        if self._fail_on_terminate:
            raise OSError("terminate failed")
        self.terminated = True
        self._running = False

    def wait(self) -> int:
        if self._fail_on_wait:
            raise OSError("wait failed")
        self.waited = True
        return 0 if self._exit_code is None else self._exit_code

    def write_stdin(self, text: str) -> None:
        if self.stdin is None:
            raise RuntimeError("process stdin not available")
        self.stdin.write(text)
        self.stdin.flush()

    def read_stdout_lines(self) -> list[str]:
        if self.stdout is None:
            return []
        return self.stdout.read_available()

    def read_stderr_lines(self) -> list[str]:
        if self.stderr is None:
            return []
        return self.stderr.read_available()

    def read_final_output(self) -> tuple[list[str], list[str]]:
        return self.read_stdout_lines(), self.read_stderr_lines()

    def stop(self) -> int:
        poll_result = self.poll()
        if poll_result is None:
            try:
                self.terminate()
                self.wait()
            except BaseException:
                pass
            poll_result = self.poll()
        return 0 if poll_result is None else poll_result

    def close_pipes(self) -> None:
        pass


def _make_session() -> PeepSession:
    return PeepSession(
        session_id="session-1",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        last_activity_at=datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
        state=SESSION_STATE_CREATED,
    )


def _make_factory() -> EventFactory:
    return EventFactory(
        session_id="session-1",
        source_type="opencode",
        source_id="opencode-test",
    )


def _make_adapter() -> OpenCodeAdapter:
    return OpenCodeAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.opencode_adapter as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
    which: Any = None,
) -> OpenCodeAdapter:
    def fake_which(name: str) -> str | None:
        if which is not None:
            return which(name)
        if name == "opencode":
            return "/usr/local/bin/opencode"
        return "/usr/bin/python3"

    monkeypatch.setattr(shutil, "which", fake_which)
    _patch_popen(monkeypatch, fake)
    return _make_adapter()


def _running_adapter(
    monkeypatch: pytest.MonkeyPatch,
    stdout: _FakeStream | None = None,
    stderr: _FakeStream | None = None,
    stdin: _FakeStdin | None = None,
    keep_lifecycle: bool = False,
) -> tuple[OpenCodeAdapter, _FakeStdin]:
    if stdin is None:
        stdin = _FakeStdin()
    fake = _FakeProcess(running=True, stdin=stdin, stdout=stdout, stderr=stderr)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    if not keep_lifecycle:
        adapter._lifecycle_events.clear()  # noqa: SLF001
    return adapter, stdin


def _make_command(
    command_id: str = "cmd-1",
    text: str = 'run "hello"',
) -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def test_executable_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: calls.append(name) or "/usr/local/bin/opencode",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    assert "opencode" in calls


def test_executable_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "OpenCode executable not found"


def test_python3_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "opencode":
            return "/usr/local/bin/opencode"
        return "/usr/bin/python3" if name == "python3" else None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert calls[1] == "python3"
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/usr/bin/python3"


def test_python_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "opencode":
            return "/usr/local/bin/opencode"
        return "/usr/bin/python" if name == "python" else None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert "python3" in calls
    assert "python" in calls
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/usr/bin/python"


def test_matching_session_accepted() -> None:
    adapter = _make_adapter()
    assert adapter.session.session_id == "session-1"


def test_mismatched_session_rejected() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id="other",
        source_type="opencode",
        source_id="opencode-test",
    )
    try:
        OpenCodeAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_start_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_stop_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        PROCESS_EXITED,
        SESSION_ENDED,
    ]


def test_natural_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert events[-2].event_type == PROCESS_EXITED
    assert events[-1].event_type == SESSION_ENDED
    assert events[-2].payload == {"process_id": 9001, "exit_code": 3}


def test_lifecycle_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=0,
        stdin=_FakeStdin(),
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.submit(command)
    fake._running = False  # noqa: SLF001
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        SESSION_STARTED,
        PROCESS_STARTED,
        COMMAND_OBSERVED,
        COMMAND_COMPLETED,
        PROCESS_EXITED,
        SESSION_ENDED,
    ]


def test_duplicate_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    adapter.stop()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001


def test_lifecycle_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["__PEEP_COMMAND_START__:!!!\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    try:
        adapter.poll()
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_valid_arguments_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)


def test_executable_prefix_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text='opencode run "hello"')
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command_text must omit the opencode executable"
    else:
        raise AssertionError("expected ValueError")


def test_quoted_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text='run --model openai:gpt-5 "hello world"')
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)


def test_malformed_quoting(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text='run "unterminated')
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_duplicate_command_rejection(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)
    try:
        adapter.submit(command)
    except RuntimeError as exc:
        assert str(exc) == "command already pending"
    else:
        raise AssertionError("expected RuntimeError")


def test_session_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    command = PeepCommand(
        command_id="cmd-x",
        session_id="other",
        command_text='run "hi"',
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_write_rollback(monkeypatch: pytest.MonkeyPatch) -> None:
    stdin = _FakeStdin(fail_on_write=True)
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch, stdin=stdin)
    try:
        adapter.submit(command)
    except OSError:
        pass
    else:
        raise AssertionError("expected OSError")
    assert command.command_id not in adapter._pending_commands  # noqa: SLF001


def test_flush_rollback(monkeypatch: pytest.MonkeyPatch) -> None:
    stdin = _FakeStdin(fail_on_flush=True)
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch, stdin=stdin)
    try:
        adapter.submit(command)
    except OSError:
        pass
    else:
        raise AssertionError("expected OSError")
    assert command.command_id not in adapter._pending_commands  # noqa: SLF001


def test_worker_source_compiles() -> None:
    compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec")


def _encode_packet(start: str, end_base: str, command_text: str) -> str:
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": command_text,
    }
    return base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


def test_worker_invokes_run_correctly(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    calls: list[list[str]] = []

    class _Result:
        returncode = 0
        stdout = "response\n"
        stderr = ""

    def fake_run(args: list[str], **_: object) -> _Result:
        calls.append(args)
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, 'run "hello"')
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert calls == [["/usr/local/bin/opencode", "run", "hello"]]


def test_worker_shell_false(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    captured: dict[str, object] = {}

    class _Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(args: list[str], **kwargs: object) -> _Result:
        captured["kwargs"] = kwargs
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, 'run "hi"')
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert captured["kwargs"].get("shell", False) is False


def test_worker_delivers_exact_contract_via_stdin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    delivered: list[str | None] = []

    class _Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(args: list[str], **kwargs: object) -> _Result:
        delivered.append(kwargs.get("input"))
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    contract = "  refine the design\r\n\tand verify  "
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, contract)
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert delivered == [contract]
    assert out.getvalue().count(end_base + ":0") == 1


def test_worker_stdout_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    class _Result:
        returncode = 0
        stdout = "Hello from OpenCode\n"
        stderr = ""

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Result())
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, 'run "hi"')
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "Hello from OpenCode" in out.getvalue()


def test_worker_stderr_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    class _Result:
        returncode = 1
        stdout = ""
        stderr = "no provider configured\n"

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Result())
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, 'run "hi"')
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "no provider configured" in err.getvalue()


def test_worker_return_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    class _Result:
        returncode = 2
        stdout = ""
        stderr = ""

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Result())
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, 'run "hi"')
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert end_base + ":2" in out.getvalue()


def test_worker_survives_command_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    results = iter(
        [
            type("R", (), {"returncode": 1, "stdout": "", "stderr": "err"})(),
            type("R", (), {"returncode": 0, "stdout": "ok\n", "stderr": ""})(),
        ]
    )

    def fake_run(*_: object, **__: object) -> object:
        return next(results)

    monkeypatch.setattr(subprocess, "run", fake_run)
    start1 = encode_command_start("cmd-1")
    end1 = encode_command_end_prefix("cmd-1")
    start2 = encode_command_start("cmd-2")
    end2 = encode_command_end_prefix("cmd-2")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(
        _encode_packet(start1, end1, 'run "bad"') + "\n"
        + _encode_packet(start2, end2, 'run "good"') + "\n"
    )
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/local/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_OPENCODE_WORKER, "<peep-opencode-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "ok" in out.getvalue()
    assert end2 + ":0" in out.getvalue()


def test_observed_event(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
    assert len(observed) == 1
    assert observed[0].payload == {
        "command_id": "cmd-1",
        "command_text": 'run "hello"',
    }


def test_completed_event(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert len(completed) == 1
    assert completed[0].payload == {"command_id": "cmd-1", "exit_code": 0}


def test_stdout_event(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDOUT
    assert events[0].payload == {"text": "hello\n"}


def test_stderr_event(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDERR
    assert events[0].payload == {"text": "boom\n"}


def test_marker_suppression(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    adapter.poll()
    assert adapter.read_stdout() == ["hello\n"]


def test_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types[types.index(COMMAND_OBSERVED) + 1] == OUTPUT_STDOUT
    assert types[types.index(OUTPUT_STDOUT) + 1] == COMMAND_COMPLETED


def test_unknown_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_start("unknown") + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_malformed_boundary_propagation(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["__PEEP_COMMAND_START__:!!!\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    try:
        adapter.poll()
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_execution_adapter_compatibility() -> None:
    from peep.adapter import ExecutionAdapter

    adapter: ExecutionAdapter = _make_adapter()
    assert adapter is not None


def test_host_persistence(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.host import ExecutionHost
    from peep.store import EventStore

    store = EventStore(tmp_path / "events.db")
    try:
        session = _make_session()
        factory = _make_factory()
        host = ExecutionHost(session, store)
        event = factory.create(OUT, payload={"text": "hello\n"})
        host.publish(event)
        assert store.get_event(event.event_id) == event
    finally:
        store.close()


def test_replay_compatibility(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.replay import EventReplay
    from peep.store import EventStore

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        event = factory.create(OUT, payload={"text": "hello\n"})
        store.append_event(event)
        replay = EventReplay(store)
        replayed = list(replay.events())
        assert len(replayed) == 1
        assert replayed[0].payload == {"text": "hello\n"}
    finally:
        store.close()


def test_subscription_compatibility(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.store import EventStore
    from peep.subscription import EventSubscription

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        store.append_event(factory.create(OUT, payload={"text": "hi\n"}))
        sub = EventSubscription(store)
        events = sub.poll()
        assert len(events) == 1
        assert events[0].payload == {"text": "hi\n"}
    finally:
        store.close()


def test_watch_compatibility(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.store import EventStore
    from peep.subscription import EventSubscription
    from peep.watch import EventWatch

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        store.append_event(factory.create(OUT, payload={"text": "hi\n"}))
        watch = EventWatch(EventSubscription(store))
        calls: list[PeepEvent] = []
        result = watch.run(calls.append)
        assert result == 1
        assert calls[0].payload == {"text": "hi\n"}
    finally:
        store.close()


def test_package_export() -> None:
    import peep

    assert peep.OpenCodeAdapter is OpenCodeAdapter

def test_idle_live_poll_returns_promptly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    assert adapter.poll() == []


def test_stdout_only_live_output_observable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["M file.txt\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["M file.txt\n"]


def test_stderr_only_live_output_observable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["warn\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["warn\n"]


def test_utf8_output_survives_poll(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\u00e9\u4e2d\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["\u00e9\u4e2d\n"]


def test_invalid_bytes_do_not_crash_poll(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\ufffd\ufffd\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["\ufffd\ufffd\n"]


def test_final_output_delivered_before_exit_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.events import OUTPUT_STDOUT, PROCESS_EXITED, SESSION_ENDED

    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=0,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["tail line\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types[types.index(OUTPUT_STDOUT) + 1] == PROCESS_EXITED
    assert events[-1].event_type == SESSION_ENDED


def test_stop_tolerates_child_exit_race(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001

    def racy_terminate() -> None:
        fake._running = False  # noqa: SLF001
        raise ProcessLookupError("already exited")

    monkeypatch.setattr(fake, "terminate", racy_terminate)
    adapter.stop()
    assert adapter.process is None


def test_stop_terminates_running_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.stop()
    assert fake.terminated is True
    assert adapter.process is None
