from __future__ import annotations

import base64
import hashlib
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import peep.cmd_adapter
from peep.boundary import encode_command_end, encode_command_end_prefix, encode_command_start
from peep.cmd_adapter import CommandPromptAdapter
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
from peep.session import SESSION_STATE_CREATED, PeepSession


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
        source_type="cmd",
        source_id="cmd-test",
    )


def _make_adapter() -> CommandPromptAdapter:
    return CommandPromptAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.cmd_adapter as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> CommandPromptAdapter:
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: "C:\\Windows\\System32\\cmd.exe",
    )
    _patch_popen(monkeypatch, fake)
    return _make_adapter()


def _running_adapter(
    monkeypatch: pytest.MonkeyPatch,
    stdout: _FakeStream | None = None,
    stderr: _FakeStream | None = None,
    stdin: _FakeStdin | None = None,
    keep_lifecycle: bool = False,
) -> tuple[CommandPromptAdapter, _FakeStdin]:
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
    text: str = "echo hello",
) -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


@pytest.fixture(autouse=True)
def _isolate_cmd_temp_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        tmp_path / "PEEP",
    )


def _temp_command_file(text: str) -> Path:
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    token = hashlib.sha256(encoded.encode("ascii")).hexdigest()
    return peep.cmd_adapter.PEEP_CMD_TEMP_DIR / f"peep-{token}.cmd"


_REAL_PEEP_CMD_TEMP_DIR = Path(r"D:\ARCHETemp\PEEP")
_CMD_EXECUTABLE = shutil.which("cmd.exe")


def _run_real_command(
    text: str,
    timeout: float = 15.0,
) -> tuple[list[PeepEvent], PeepEvent | None]:
    adapter = CommandPromptAdapter(_make_session(), _make_factory())
    adapter.start()
    command = _make_command(text=text)
    adapter.submit(command)
    events: list[PeepEvent] = []
    completed: PeepEvent | None = None
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            polled = adapter.poll()
            events.extend(polled)
            for event in polled:
                if event.event_type == COMMAND_COMPLETED:
                    completed = event
            if completed is not None:
                break
            time.sleep(0.05)
    finally:
        adapter.stop()
    return events, completed


def test_matching_factory_session_accepted() -> None:
    adapter = _make_adapter()
    assert adapter.session.session_id == "session-1"


def test_mismatched_factory_session_rejected() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id="other",
        source_type="cmd",
        source_id="cmd-test",
    )
    try:
        CommandPromptAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_cmd_exe_discovery_used(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: calls.append(name) or "C:\\Windows\\System32\\cmd.exe",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    assert "cmd.exe" in calls


def test_missing_executable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "Command Prompt executable not found"


def test_launch_uses_D_Q_K(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert fake.popen_args == [
        "C:\\Windows\\System32\\cmd.exe",
        "/D",
        "/Q",
        "/K",
    ]


def test_launch_uses_redirected_text_pipes(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    kwargs = fake.popen_kwargs or {}
    assert "stdin" not in kwargs
    assert "stdout" not in kwargs
    assert "stderr" not in kwargs
    assert "text" not in kwargs


def test_launch_never_shell_true(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    kwargs = fake.popen_kwargs or {}
    assert kwargs.get("shell", False) is False


def test_start_queues_session_started(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert adapter._lifecycle_events[0].event_type == SESSION_STARTED  # noqa: SLF001


def test_start_queues_process_started(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert adapter._lifecycle_events[1].event_type == PROCESS_STARTED  # noqa: SLF001


def test_start_event_order(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_process_id_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert adapter._lifecycle_events[1].payload == {"process_id": 9001}  # noqa: SLF001


def test_first_poll_drains_start_events_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert [e.event_type for e in events] == [SESSION_STARTED, PROCESS_STARTED]
    assert adapter.poll() == []


def test_explicit_stop_creates_exit_event(monkeypatch: pytest.MonkeyPatch) -> None:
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
    assert adapter._lifecycle_events[0].event_type == PROCESS_EXITED  # noqa: SLF001


def test_explicit_stop_creates_session_ended(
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
    adapter.stop()
    assert adapter._lifecycle_events[-1].event_type == SESSION_ENDED  # noqa: SLF001


def test_stop_event_order(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_natural_exit_final_pair(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_repeated_poll_no_recreate_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.poll()
    assert adapter.poll() == []


def test_repeated_stop_no_recreate_lifecycle(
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
    adapter.stop()
    adapter.stop()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001


def test_lifecycle_creation_failure_no_partial_pair(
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
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == PROCESS_EXITED:
            raise RuntimeError("factory failed")
        return original_create(event_type, *args, **kwargs)

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.stop()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_lifecycle_polling_failure_restores_drained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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


def test_valid_command_writes_one_wrapper(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert len(stdin.written) == 1


def test_wrapper_uses_logical_newlines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "\n" in stdin.written[0]
    assert "\r\n" not in stdin.written[0]


def test_wrapper_ends_with_exactly_one_newline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.written[0].endswith("\n")
    assert not stdin.written[0].endswith("\n\n")
    assert "\r\n" not in stdin.written[0]
    assert "\r\r\n" not in stdin.written[0]


def test_wrapper_contains_start_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert encode_command_start("cmd-1") in stdin.written[0]


def test_wrapper_contains_end_marker_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert encode_command_end_prefix("cmd-1") in stdin.written[0]


def test_wrapper_contains_errorlevel(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "%errorlevel%" in stdin.written[0]


def test_start_marker_exactly_once(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.written[0].count(encode_command_start("cmd-1")) == 1


def test_end_marker_exactly_once(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.written[0].count(encode_command_end_prefix("cmd-1")) == 1


def test_boundary_like_text_no_false_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = (
        "echo __PEEP_COMMAND_START__:fake\n"
        "echo __PEEP_COMMAND_END__:fake:0"
    )
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    events = adapter.poll()
    observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert len(observed) == 1
    assert len(completed) == 1
    assert text not in stdin.written[0]
    assert not _temp_command_file(text).exists()


def test_no_powershell_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        Path(r"D:\ARCHETemp\peepdep"),
    )
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    adapter.stop()
    assert "powershell" not in stdin.written[0].lower()
    assert "pwsh" not in stdin.written[0].lower()
    assert "ScriptBlock" not in stdin.written[0]
    assert "FromBase64String" not in stdin.written[0]


def test_no_python_child_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        Path(r"D:\ARCHETemp\peepdep"),
    )
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    adapter.stop()
    assert "python" not in stdin.written[0].lower()


def test_no_certutil_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        Path(r"D:\ARCHETemp\peepdep"),
    )
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    adapter.stop()
    assert "certutil" not in stdin.written[0].lower()


def test_no_c_drive_temporary_path() -> None:
    assert _REAL_PEEP_CMD_TEMP_DIR == Path(r"D:\ARCHETemp\PEEP")
    assert "C:" not in str(_REAL_PEEP_CMD_TEMP_DIR)


def test_no_temp_var_references(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "%TEMP%" not in stdin.written[0]
    assert "%TMP%" not in stdin.written[0]


def test_raw_command_id_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "cmd-1" not in stdin.written[0]


def test_raw_command_text_absent_from_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command(text="echo hello")
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "echo hello" not in stdin.written[0]


def test_encoded_representation_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "echo hello"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    assert encoded in stdin.written[0]


def test_simple_command_transported_exactly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "echo hello"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_multiline_command_text_preserved_in_temp_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "echo one\r\necho two"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_leading_whitespace_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "  echo hi"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_trailing_whitespace_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "echo hi  "
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_quotes_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = 'echo "quoted text"'
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_ampersand_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo a & echo b"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_double_ampersand_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo a && echo b"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_pipe_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "dir | findstr x"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_double_pipe_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo a || echo b"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_redirect_out_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo a > out.txt"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_redirect_append_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo a >> out.txt"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_redirect_in_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "type in.txt < input"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_parentheses_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "if exist f (echo found)"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_caret_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo caret ^"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_percent_expression_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo %path%"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_exclamation_mark_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo bang !"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_unicode_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo caf\u00e9 \u4e2d\u6587"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert _temp_command_file(text).read_bytes() == text.encode("utf-8")
    assert text not in stdin.written[0]


def test_stdin_flushed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.flush_count == 1


def test_duplicate_pending_command_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)
    try:
        adapter.submit(command)
    except RuntimeError as exc:
        assert str(exc) == "command already pending"
    else:
        raise AssertionError("expected RuntimeError")


def test_mismatched_command_session_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    command = PeepCommand(
        command_id="cmd-x",
        session_id="other",
        command_text="echo hi",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_write_failure_removes_pending(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_flush_failure_removes_pending(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_start_marker_emits_observed(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
    assert len(observed) == 1


def test_observed_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
    assert observed[0].payload == {
        "command_id": "cmd-1",
        "command_text": "echo hello",
    }


def test_end_marker_emits_completed(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert len(completed) == 1


def test_completion_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 7) + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload == {"command_id": "cmd-1", "exit_code": 7}


def test_zero_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload["exit_code"] == 0


def test_positive_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 42) + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload["exit_code"] == 42


def test_negative_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", -1) + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload["exit_code"] == -1


def test_marker_lines_suppressed(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\r\n",
                "hello\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    adapter.poll()
    assert adapter.read_stdout() == ["hello\r\n"]


def test_unknown_boundary_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_start("unknown") + "\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_malformed_boundary_propagates_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["__PEEP_COMMAND_START__:!!!\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    try:
        adapter.poll()
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_repeated_completed_boundary_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_end("cmd-1", 0) + "\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_stdout_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["hello\r\n", "  spaced  \r\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stdout() == lines


def test_stderr_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["'echo' is not recognized\r\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stderr() == lines


def test_empty_lines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\r\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["\r\n"]


def test_stdout_event_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\r\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDOUT
    assert events[0].payload == {"text": "hello\r\n"}


def test_stderr_event_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\r\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDERR
    assert events[0].payload == {"text": "boom\r\n"}


def test_boundary_and_stdout_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\r\n",
                "hello\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types[types.index(COMMAND_OBSERVED) + 1] == OUTPUT_STDOUT
    assert types[types.index(OUTPUT_STDOUT) + 1] == COMMAND_COMPLETED


def test_stderr_follows_stdout_derived(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        stderr=_FakeStream(["boom\r\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types.index(OUTPUT_STDERR) > types.index(COMMAND_COMPLETED)


def test_raw_buffers_exclude_markers(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\r\n",
                encode_command_end("cmd-1", 0) + "\r\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    adapter.poll()
    assert adapter.read_stdout() == []


def test_repeated_poll_no_recreate_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\r\n"]),
    )
    first = adapter.poll()
    assert len(first) == 1
    assert adapter.poll() == []


def test_adapter_satisfies_execution_adapter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from peep.adapter import ExecutionAdapter

    adapter: ExecutionAdapter = _make_adapter()
    assert adapter is not None


def test_events_persist_through_host(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.host import ExecutionHost
    from peep.store import EventStore

    store = EventStore(tmp_path / "events.db")
    try:
        session = _make_session()
        factory = _make_factory()
        host = ExecutionHost(session, store)
        event = factory.create(OUT, payload={"text": "hello\r\n"})
        host.publish(event)
        assert store.get_event(event.event_id) == event
    finally:
        store.close()


def test_persisted_events_replay(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.replay import EventReplay
    from peep.store import EventStore

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        event = factory.create(OUT, payload={"text": "hello\r\n"})
        store.append_event(event)
        replay = EventReplay(store)
        replayed = list(replay.events())
        assert len(replayed) == 1
        assert replayed[0].payload == {"text": "hello\r\n"}
    finally:
        store.close()


def test_persisted_events_visible_subscription(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.store import EventStore
    from peep.subscription import EventSubscription

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        store.append_event(factory.create(OUT, payload={"text": "hi\r\n"}))
        sub = EventSubscription(store)
        events = sub.poll()
        assert len(events) == 1
        assert events[0].payload == {"text": "hi\r\n"}
    finally:
        store.close()


def test_persisted_events_dispatch_watch(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.store import EventStore
    from peep.subscription import EventSubscription
    from peep.watch import EventWatch

    store = EventStore(tmp_path / "events.db")
    try:
        factory = _make_factory()
        store.append_event(factory.create(OUT, payload={"text": "hi\r\n"}))
        watch = EventWatch(EventSubscription(store))
        calls: list[PeepEvent] = []
        result = watch.run(calls.append)
        assert result == 1
        assert calls[0].payload == {"text": "hi\r\n"}
    finally:
        store.close()


def test_package_export_references_canonical_adapter() -> None:
    import peep

    assert peep.CommandPromptAdapter is CommandPromptAdapter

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


@pytest.mark.skipif(
    sys.platform != "win32" or _CMD_EXECUTABLE is None,
    reason="real cmd.exe execution requires Windows",
)
def test_real_cmd_metacharacters_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        _REAL_PEEP_CMD_TEMP_DIR,
    )
    text = "echo alpha & echo beta"
    events, completed = _run_real_command(text)
    assert completed is not None
    assert completed.payload["exit_code"] == 0
    stdout = [e.payload["text"] for e in events if e.event_type == OUTPUT_STDOUT]
    assert any("alpha" in line for line in stdout)
    assert any("beta" in line for line in stdout)
    assert not _temp_command_file(text).exists()


@pytest.mark.skipif(
    sys.platform != "win32" or _CMD_EXECUTABLE is None,
    reason="real cmd.exe execution requires Windows",
)
def test_real_cmd_exit_code_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        _REAL_PEEP_CMD_TEMP_DIR,
    )
    text = "exit /b 42"
    events, completed = _run_real_command(text)
    assert completed is not None
    assert completed.payload["exit_code"] == 42
    assert not _temp_command_file(text).exists()


@pytest.mark.skipif(
    sys.platform != "win32" or _CMD_EXECUTABLE is None,
    reason="real cmd.exe execution requires Windows",
)
def test_real_cmd_unicode_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        peep.cmd_adapter,
        "PEEP_CMD_TEMP_DIR",
        _REAL_PEEP_CMD_TEMP_DIR,
    )
    text = "echo caf\u00e9"
    events, completed = _run_real_command(text)
    assert completed is not None
    assert completed.payload["exit_code"] == 0
    stdout = [e.payload["text"] for e in events if e.event_type == OUTPUT_STDOUT]
    assert any("caf\u00e9" in line for line in stdout)
    assert not _temp_command_file(text).exists()
