from __future__ import annotations

import base64
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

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
from peep.powershell import PowerShellAdapter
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
        source_type="powershell",
        source_id="powershell-test",
    )


def _make_adapter() -> PowerShellAdapter:
    return PowerShellAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.powershell as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def test_pwsh_preferred(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "pwsh.exe":
            return r"C:\Program Files\PowerShell\7\pwsh.exe"
        return None

    monkeypatch.setattr(shutil, "which", fake_which)
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    assert calls[0] == "pwsh.exe"
    assert fake.popen_args is not None
    assert fake.popen_args[0].endswith("pwsh.exe")


def test_powershell_fallback(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "powershell.exe":
            return r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        return None

    monkeypatch.setattr(shutil, "which", fake_which)
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    assert "pwsh.exe" in calls
    assert "powershell.exe" in calls
    assert fake.popen_args is not None
    assert fake.popen_args[0].endswith("powershell.exe")


def test_executable_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "PowerShell executable not found"


def test_start_launches_process(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess()
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    assert adapter.process is fake
    assert fake.popen_args is not None


def test_second_start_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    try:
        adapter.start()
    except RuntimeError as exc:
        assert str(exc) == "adapter already running"
    else:
        raise AssertionError("expected RuntimeError")


def test_stop_clears_process(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=True)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    adapter.stop()
    assert adapter.process is None
    assert fake.terminated is True
    assert fake.waited is True


def test_stop_twice_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=True)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    adapter.start()
    adapter.stop()
    adapter.stop()


def test_running_state(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=True)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)

    adapter = _make_adapter()
    assert adapter.is_running() is False
    adapter.start()
    assert adapter.is_running() is True
    fake._running = False  # noqa: SLF001 - simulate process exit
    assert adapter.is_running() is False


def test_poll_returns_empty_list() -> None:
    adapter = _make_adapter()
    assert adapter.poll() == []


def _make_command() -> PeepCommand:
    return PeepCommand(
        command_id="cmd-1",
        session_id="session-1",
        command_text="Get-Date",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def _running_adapter(
    monkeypatch: pytest.MonkeyPatch,
    stdout: _FakeStream | None = None,
    stderr: _FakeStream | None = None,
    stdin: _FakeStdin | None = None,
    keep_lifecycle: bool = False,
) -> tuple[PowerShellAdapter, _FakeStdin]:
    if stdin is None:
        stdin = _FakeStdin()
    fake = _FakeProcess(running=True, stdin=stdin, stdout=stdout, stderr=stderr)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    if not keep_lifecycle:
        adapter._lifecycle_events.clear()  # noqa: SLF001
    return adapter, stdin


def test_adapter_writes_command_text(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(_make_command())
    assert "R2V0LURhdGU=" in stdin.written[0]


def test_adapter_appends_newline(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(_make_command())
    assert stdin.written[0].endswith("\n")


def test_adapter_flushes_stdin(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(_make_command())
    assert stdin.flushed is True


def test_adapter_rejects_stopped_state(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    adapter.stop()
    try:
        adapter.submit(_make_command())
    except RuntimeError as exc:
        assert str(exc) == "adapter not running"
    else:
        raise AssertionError("expected RuntimeError")


def test_stdout_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["hello\n", "  spaced  \n", "world"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stdout() == lines


def test_stderr_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["error: bad\n", "line"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stderr() == lines


def test_stdout_order_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = [f"line-{i}\n" for i in range(5)]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stdout() == lines


def test_stderr_order_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = [f"err-{i}\n" for i in range(5)]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stderr() == lines


def test_read_stdout_clears_buffer(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["a\n", "b\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["a\n", "b\n"]
    assert adapter.read_stdout() == []


def test_read_stderr_clears_buffer(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["x\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["x\n"]
    assert adapter.read_stderr() == []


def test_empty_stdout_returns_empty_list(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch, stdout=_FakeStream([]))
    adapter.poll()
    assert adapter.read_stdout() == []


def test_empty_stderr_returns_empty_list(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch, stderr=_FakeStream([]))
    adapter.poll()
    assert adapter.read_stderr() == []


def test_poll_returns_empty_list_with_no_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    assert adapter.poll() == []


def test_matching_factory_session_is_accepted() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id=session.session_id,
        source_type="powershell",
        source_id="powershell-test",
    )
    adapter = PowerShellAdapter(session, factory)
    assert adapter.session is session


def test_mismatched_factory_session_raises() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id="other-session",
        source_type="powershell",
        source_id="powershell-test",
    )
    try:
        PowerShellAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_stopped_adapter_poll_returns_empty_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    adapter.stop()
    events = adapter.poll()
    assert [e.event_type for e in events] == [PROCESS_EXITED, SESSION_ENDED]
    assert adapter.poll() == []


def test_one_stdout_line_creates_one_stdout_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert len(events) == 1
    assert events[0].event_type == OUTPUT_STDOUT


def test_one_stderr_line_creates_one_stderr_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert len(events) == 1
    assert events[0].event_type == OUTPUT_STDERR


def test_multiple_stdout_lines_create_one_event_per_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lines = ["a\n", "b\n", "c\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    events = adapter.poll()
    assert len(events) == 3
    assert all(e.event_type == OUTPUT_STDOUT for e in events)


def test_multiple_stderr_lines_create_one_event_per_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lines = ["a\n", "b\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    events = adapter.poll()
    assert len(events) == 2
    assert all(e.event_type == OUTPUT_STDERR for e in events)


def test_stdout_events_precede_stderr_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["o1\n", "o2\n"]),
        stderr=_FakeStream(["e1\n", "e2\n"]),
    )
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        OUTPUT_STDOUT,
        OUTPUT_STDOUT,
        OUTPUT_STDERR,
        OUTPUT_STDERR,
    ]


def test_stdout_payload_contains_exact_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "hello\n"}


def test_stderr_payload_contains_exact_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "boom\n"}


def test_stdout_newlines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["a\nb\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "a\nb\n"}


def test_stderr_newlines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["x\ny\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "x\ny\n"}


def test_empty_stdout_lines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "\n"}


def test_empty_stderr_lines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {"text": "\n"}


def test_repeated_poll_does_not_recreate_earlier_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    first = adapter.poll()
    assert len(first) == 1
    second = adapter.poll()
    assert second == []


def test_event_session_matches_adapter_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].session_id == adapter.session.session_id


def test_event_source_type_from_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].source_type == "powershell"


def test_event_source_id_from_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].source_id == "powershell-test"


def test_sequences_increase_across_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["a\n", "b\n"]),
        stderr=_FakeStream(["c\n"]),
    )
    events = adapter.poll()
    assert [e.sequence for e in events] == [2, 3, 4]


def test_read_stdout_still_returns_raw_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["hello\n"]


def test_read_stderr_still_returns_raw_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["boom\n"]


def test_reading_raw_buffers_does_not_alter_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    adapter.read_stdout()
    assert events[0].payload == {"text": "hello\n"}


def _make_command_with_id(command_id: str, text: str = "Get-Date") -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def _submit_command(
    monkeypatch: pytest.MonkeyPatch,
    command: PeepCommand,
    stdout: _FakeStream | None = None,
    stderr: _FakeStream | None = None,
    stdin: _FakeStdin | None = None,
) -> tuple[PowerShellAdapter, _FakeStdin]:
    adapter, fake_stdin = _running_adapter(
        monkeypatch,
        stdout=stdout,
        stderr=stderr,
        stdin=stdin,
    )
    adapter.submit(command)
    return adapter, fake_stdin


def test_valid_command_registered_pending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(monkeypatch, command)
    assert command.command_id in adapter._pending_commands  # noqa: SLF001


def test_invalid_command_propagates_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    invalid = _make_command_with_id("")
    try:
        adapter.submit(invalid)
    except ValueError as exc:
        assert str(exc) == "command_id must not be empty"
    else:
        raise AssertionError("expected ValueError")


def test_mismatched_session_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    command = PeepCommand(
        command_id="cmd-x",
        session_id="other-session",
        command_text="Get-Date",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_duplicate_pending_command_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(monkeypatch, command)
    try:
        adapter.submit(command)
    except RuntimeError as exc:
        assert str(exc) == "command already pending"
    else:
        raise AssertionError("expected RuntimeError")


def test_command_text_base64_encoded_in_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    expected = base64.b64encode(b"Get-Date").decode("ascii")
    assert expected in stdin.written[0]


def test_raw_command_text_absent_from_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert "Get-Date" not in stdin.written[0]


def test_raw_command_id_absent_from_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert "cmd-1" not in stdin.written[0]


def test_start_marker_token_in_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert encode_command_start("cmd-1") in stdin.written[0]


def test_end_marker_base_in_wrapper(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert encode_command_end_prefix("cmd-1") in stdin.written[0]


def test_wrapper_ends_with_exactly_one_newline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert stdin.written[0].endswith("\n")
    assert not stdin.written[0].endswith("\n\n")


def test_stdin_flushed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    _, stdin = _submit_command(monkeypatch, command)
    assert stdin.flush_count == 1


def test_write_failure_removes_pending_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failing = _FakeStdin(fail_on_write=True)
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch, stdin=failing)
    try:
        adapter.submit(command)
    except OSError:
        pass
    else:
        raise AssertionError("expected OSError")
    assert command.command_id not in adapter._pending_commands  # noqa: SLF001


def test_flush_failure_removes_pending_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failing = _FakeStdin(fail_on_flush=True)
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch, stdin=failing)
    try:
        adapter.submit(command)
    except OSError:
        pass
    else:
        raise AssertionError("expected OSError")
    assert command.command_id not in adapter._pending_commands  # noqa: SLF001


def test_multiline_command_text_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "Write-Output 'one'\nWrite-Output 'two'"
    command = _make_command_with_id("cmd-ml", text=text)
    _, stdin = _submit_command(monkeypatch, command)
    wrapper = stdin.written[0]
    embedded = _extract_encoded_text(wrapper)
    assert base64.b64decode(embedded).decode("utf-8") == text


def test_unicode_command_text_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "Write-Output '\u00e9\u4e2d'"
    command = _make_command_with_id("cmd-uni", text=text)
    _, stdin = _submit_command(monkeypatch, command)
    wrapper = stdin.written[0]
    embedded = _extract_encoded_text(wrapper)
    assert base64.b64decode(embedded).decode("utf-8") == text


def test_quotes_braces_command_text_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "if ($true) { Write-Output '}\"\\'; }"
    command = _make_command_with_id("cmd-quote", text=text)
    _, stdin = _submit_command(monkeypatch, command)
    wrapper = stdin.written[0]
    embedded = _extract_encoded_text(wrapper)
    assert base64.b64decode(embedded).decode("utf-8") == text


def test_start_marker_emits_observed_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
    )
    events = adapter.poll()
    assert len(events) == 1
    assert events[0].event_type == COMMAND_OBSERVED


def test_observed_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {
        "command_id": "cmd-1",
        "command_text": "Get-Date",
    }


def test_start_marker_absent_from_raw_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == []


def test_start_marker_no_stdout_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
    )
    events = adapter.poll()
    assert all(e.event_type != OUTPUT_STDOUT for e in events)


def test_end_marker_emits_completed_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
    )
    events = adapter.poll()
    assert len(events) == 1
    assert events[0].event_type == COMMAND_COMPLETED


def test_completed_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 7) + "\n"]),
    )
    events = adapter.poll()
    assert events[0].payload == {
        "command_id": "cmd-1",
        "exit_code": 7,
    }


def test_zero_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
    )
    events = adapter.poll()
    assert events[0].payload["exit_code"] == 0


def test_positive_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 42) + "\n"]),
    )
    events = adapter.poll()
    assert events[0].payload["exit_code"] == 42


def test_negative_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", -1) + "\n"]),
    )
    events = adapter.poll()
    assert events[0].payload["exit_code"] == -1


def test_end_marker_absent_from_raw_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == []


def test_end_marker_no_stdout_event(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
    )
    events = adapter.poll()
    assert all(e.event_type != OUTPUT_STDOUT for e in events)


def test_end_marker_removes_pending_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
    )
    adapter.poll()
    assert "cmd-1" not in adapter._pending_commands  # noqa: SLF001


def test_unknown_start_marker_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("unknown") + "\n"]),
    )
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_unknown_end_marker_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_end("unknown", 0) + "\n"]),
    )
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_malformed_start_marker_propagates_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(["__PEEP_COMMAND_START__:!!!\n"]),
    )
    try:
        adapter.poll()
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_malformed_end_marker_propagates_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(["__PEEP_COMMAND_END__:!!!:0\n"]),
    )
    try:
        adapter.poll()
    except ValueError as exc:
        assert str(exc) == "invalid command boundary"
    else:
        raise AssertionError("expected ValueError")


def test_marker_text_middle_remains_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [f"prefix {encode_command_start('cmd-1')}\n"]
        ),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDOUT
    assert adapter.read_stdout() == [f"prefix {encode_command_start('cmd-1')}\n"]


def test_repeated_start_marker_emits_another_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_start("cmd-1") + "\n",
            ]
        ),
    )
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        COMMAND_OBSERVED,
        COMMAND_OBSERVED,
    ]


def test_boundary_after_completion_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
                encode_command_start("cmd-1") + "\n",
            ]
        ),
    )
    try:
        adapter.poll()
    except RuntimeError as exc:
        assert str(exc) == "unknown command boundary"
    else:
        raise AssertionError("expected RuntimeError")


def test_start_output_end_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
    )
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        COMMAND_OBSERVED,
        OUTPUT_STDOUT,
        COMMAND_COMPLETED,
    ]


def test_multiple_commands_preserve_stdout_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cmd_a = _make_command_with_id("cmd-a", text="Write-Output 'a'")
    cmd_b = _make_command_with_id("cmd-b", text="Write-Output 'b'")
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-a") + "\n",
                "a-out\n",
                encode_command_end("cmd-a", 0) + "\n",
                encode_command_start("cmd-b") + "\n",
                "b-out\n",
                encode_command_end("cmd-b", 0) + "\n",
            ]
        ),
    )
    adapter.submit(cmd_a)
    adapter.submit(cmd_b)
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        COMMAND_OBSERVED,
        OUTPUT_STDOUT,
        COMMAND_COMPLETED,
        COMMAND_OBSERVED,
        OUTPUT_STDOUT,
        COMMAND_COMPLETED,
    ]


def test_stderr_after_stdout_events(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        COMMAND_OBSERVED,
        COMMAND_COMPLETED,
        OUTPUT_STDERR,
    ]


def test_sequences_increase_across_boundary_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert [e.sequence for e in events] == [2, 3, 4, 5]


def test_stop_clears_pending_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(monkeypatch, command)
    adapter.stop()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_stop_twice_leaves_pending_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(monkeypatch, command)
    adapter.stop()
    adapter.stop()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_ordinary_stdout_available_after_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["hello\n"]


def test_marker_lines_never_in_raw_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
    )
    adapter.poll()
    assert adapter.read_stdout() == []


def test_stderr_available_after_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
        stderr=_FakeStream(["boom\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["boom\n"]


def test_repeated_poll_no_recreate_boundary_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _submit_command(
        monkeypatch,
        command,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
    )
    first = adapter.poll()
    assert len(first) == 2
    second = adapter.poll()
    assert second == []


def _extract_encoded_text(wrapper: str) -> str:
    marker = "FromBase64String('"
    start = wrapper.index(marker) + len(marker)
    end = wrapper.index("')", start)
    return wrapper[start:end]


def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> PowerShellAdapter:
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: r"C:\Program Files\PowerShell\7\pwsh.exe",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    return adapter


def test_successful_start_creates_started_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001
    assert adapter._lifecycle_events[1].event_type == PROCESS_STARTED  # noqa: SLF001


def test_started_event_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[1].payload == {"process_id": 9001}  # noqa: SLF001


def test_first_poll_returns_started_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    events = adapter.poll()
    assert [e.event_type for e in events] == [SESSION_STARTED, PROCESS_STARTED]


def test_second_poll_no_repeat_started_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    adapter.poll()
    assert adapter.poll() == []


def test_started_event_session_from_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[1].session_id == "session-1"  # noqa: SLF001


def test_started_event_source_from_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[1].source_type == "powershell"  # noqa: SLF001
    assert adapter._lifecycle_events[1].source_id == "powershell-test"  # noqa: SLF001


def test_started_event_sequence_participates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    started = adapter.poll()
    stdout = _FakeStream(["hello\n"])
    fake = _FakeProcess(
        running=True,
        stdin=_FakeStdin(),
        stdout=stdout,
        stderr=_FakeStream([]),
    )
    adapter.process = fake  # noqa: SLF001
    events = adapter.poll()
    assert started[0].sequence == 0
    assert started[1].sequence == 1
    assert events[0].sequence == 2


def test_event_creation_failure_terminates_and_waits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)

    def failing_create(*_args: object, **_kwargs: object) -> PeepEvent:
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.start()
    except RuntimeError as exc:
        assert str(exc) == "factory failed"
    else:
        raise AssertionError("expected RuntimeError")
    assert fake.terminated is True
    assert fake.waited is True
    assert adapter.process is None
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_stop_running_creates_exit_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001
    assert adapter._lifecycle_events[0].event_type == PROCESS_EXITED  # noqa: SLF001


def test_explicit_stop_exit_payload_exact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert adapter._lifecycle_events[0].payload == {  # noqa: SLF001
        "process_id": 9001,
        "exit_code": 0,
    }


def test_stop_already_exited_uses_poll_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=False, pid=9001, exit_code=5)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert adapter._lifecycle_events[0].payload == {  # noqa: SLF001
        "process_id": 9001,
        "exit_code": 5,
    }


def test_poll_after_stop_returns_exit_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    events = adapter.poll()
    assert [e.event_type for e in events] == [PROCESS_EXITED, SESSION_ENDED]
    assert adapter.poll() == []


def test_stop_twice_one_exit_event(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    adapter.stop()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001


def test_stop_no_process_no_event(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(running=True))
    adapter.start()
    adapter.stop()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_successful_stop_clears_pending_commands(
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
    command = _make_command()
    adapter.submit(command)
    adapter.stop()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_stop_tolerates_terminate_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        fail_on_terminate=True,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    command = _make_command()
    adapter.submit(command)
    adapter.stop()
    assert adapter.process is None
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_stop_tolerates_wait_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        fail_on_wait=True,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    command = _make_command()
    adapter.submit(command)
    adapter.stop()
    assert adapter.process is None
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_exit_event_creation_failure_preserves_state(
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
    command = _make_command()
    adapter.submit(command)
    adapter._lifecycle_events.clear()  # noqa: SLF001

    def failing_create(*_args: object, **_kwargs: object) -> PeepEvent:
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.stop()
    except RuntimeError as exc:
        assert str(exc) == "factory failed"
    else:
        raise AssertionError("expected RuntimeError")
    assert adapter.process is fake
    assert "cmd-1" in adapter._pending_commands  # noqa: SLF001
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_stop_queues_exit_events_on_terminate_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001, fail_on_terminate=True)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert [e.event_type for e in adapter._lifecycle_events] == [
        PROCESS_EXITED,
        SESSION_ENDED,
    ]


def test_natural_exit_creates_exit_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=False, pid=9001, exit_code=3)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    exit_events = [e for e in events if e.event_type == PROCESS_EXITED]
    assert len(exit_events) == 1
    assert exit_events[0].payload == {"process_id": 9001, "exit_code": 3}


def test_natural_exit_preserves_pid_and_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=False, pid=777, exit_code=9)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    exit_event = [e for e in events if e.event_type == PROCESS_EXITED][0]
    assert exit_event.payload["process_id"] == 777
    assert exit_event.payload["exit_code"] == 9


def test_natural_exit_clears_process(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=False, pid=9001, exit_code=3)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.poll()
    assert adapter.process is None


def test_natural_exit_clears_pending_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    command = _make_command()
    adapter.submit(command)
    fake._running = False  # noqa: SLF001
    adapter.poll()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_natural_exit_no_repeat(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(running=False, pid=9001, exit_code=3)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.poll()
    assert adapter.poll() == []


def test_natural_exit_stdout_before_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["hello\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types.index(PROCESS_EXITED) > types.index(OUTPUT_STDOUT)


def test_natural_exit_stderr_before_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream(["boom\n"]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types.index(PROCESS_EXITED) > types.index(OUTPUT_STDERR)


def test_natural_exit_boundary_before_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=3,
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
    types = [e.event_type for e in events]
    assert types.index(PROCESS_EXITED) > types.index(COMMAND_COMPLETED)


def test_exit_event_final_in_list(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["hello\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert events[-2].event_type == PROCESS_EXITED
    assert events[-1].event_type == SESSION_ENDED


def test_started_precedes_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter_with_process(
        monkeypatch,
        _FakeProcess(
            running=True,
            pid=9001,
            stdin=_FakeStdin(),
            stdout=_FakeStream(["hello\n"]),
            stderr=_FakeStream([]),
        ),
    )
    adapter.start()
    events = adapter.poll()
    assert events[0].event_type == SESSION_STARTED
    assert events[1].event_type == PROCESS_STARTED
    assert events[2].event_type == OUTPUT_STDOUT


def test_started_precedes_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter_with_process(
        monkeypatch,
        _FakeProcess(
            running=True,
            pid=9001,
            stdin=_FakeStdin(),
            stdout=_FakeStream([]),
            stderr=_FakeStream(["boom\n"]),
        ),
    )
    adapter.start()
    events = adapter.poll()
    assert events[0].event_type == SESSION_STARTED
    assert events[1].event_type == PROCESS_STARTED
    assert events[2].event_type == OUTPUT_STDERR


def test_started_precedes_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter = _adapter_with_process(
        monkeypatch,
        _FakeProcess(
            running=True,
            pid=9001,
            stdin=_FakeStdin(),
            stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
            stderr=_FakeStream([]),
        ),
    )
    adapter.start()
    adapter.submit(command)
    events = adapter.poll()
    assert events[0].event_type == SESSION_STARTED
    assert events[1].event_type == PROCESS_STARTED
    assert events[2].event_type == COMMAND_OBSERVED


def test_started_and_exit_order_when_stop_before_poll(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(
        monkeypatch,
        _FakeProcess(running=True, pid=9001, stdin=_FakeStdin()),
    )
    adapter.start()
    adapter.stop()
    events = adapter.poll()
    assert [e.event_type for e in events] == [
        SESSION_STARTED,
        PROCESS_STARTED,
        PROCESS_EXITED,
        SESSION_ENDED,
    ]


def test_poll_failure_restores_lifecycle_events(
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
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001
    assert [e.event_type for e in adapter._lifecycle_events] == [
        SESSION_STARTED,
        PROCESS_STARTED,
    ]  # noqa: SLF001


def test_restored_lifecycle_events_retain_order(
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
    assert [e.event_type for e in adapter._lifecycle_events] == [
        SESSION_STARTED,
        PROCESS_STARTED,
    ]  # noqa: SLF001


def test_marker_lines_remain_suppressed_with_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    fake = _FakeProcess(
        running=True,
        pid=9001,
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
    events = adapter.poll()
    stdout_event_types = [
        e.event_type
        for e in events
        if e.event_type not in (SESSION_STARTED, PROCESS_STARTED)
    ]
    assert stdout_event_types == [COMMAND_OBSERVED, COMMAND_COMPLETED]
    assert adapter.read_stdout() == []


def test_ordinary_raw_buffers_unchanged_with_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["hello\n"]),
        stderr=_FakeStream(["boom\n"]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.poll()
    assert adapter.read_stdout() == ["hello\n"]
    assert adapter.read_stderr() == ["boom\n"]


def test_successful_start_creates_session_started_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert len(adapter._lifecycle_events) == 2  # noqa: SLF001
    assert adapter._lifecycle_events[0].event_type == SESSION_STARTED  # noqa: SLF001


def test_session_start_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[0].payload == {"session_id": "session-1"}  # noqa: SLF001


def test_session_start_precedes_process_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_first_poll_returns_session_and_process_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    events = adapter.poll()
    assert [e.event_type for e in events] == [SESSION_STARTED, PROCESS_STARTED]


def test_repeated_poll_no_recreate_session_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    adapter.poll()
    assert adapter.poll() == []


def test_start_sets_session_started_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    assert adapter._session_started is False  # noqa: SLF001
    adapter.start()
    assert adapter._session_started is True  # noqa: SLF001


def test_failed_session_start_creation_terminates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)

    def failing_create(*_args: object, **_kwargs: object) -> PeepEvent:
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.start()
    except RuntimeError as exc:
        assert str(exc) == "factory failed"
    else:
        raise AssertionError("expected RuntimeError")
    assert fake.terminated is True
    assert fake.waited is True
    assert adapter._session_started is False  # noqa: SLF001
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_failed_session_start_leaves_flag_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)

    def failing_create(*_args: object, **_kwargs: object) -> PeepEvent:
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.start()
    except RuntimeError:
        pass
    assert adapter._session_started is False  # noqa: SLF001


def test_failed_process_start_leaves_flag_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == SESSION_STARTED:
            return original_create(event_type, *args, **kwargs)
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.start()
    except RuntimeError as exc:
        assert str(exc) == "factory failed"
    else:
        raise AssertionError("expected RuntimeError")
    assert adapter._session_started is False  # noqa: SLF001
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_failed_process_start_queues_neither(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(running=True, pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == SESSION_STARTED:
            return original_create(event_type, *args, **kwargs)
        raise RuntimeError("factory failed")

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.start()
    except RuntimeError:
        pass
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_session_start_session_identity_from_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[0].session_id == "session-1"  # noqa: SLF001


def test_session_start_sequence_before_process_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[0].sequence == 0  # noqa: SLF001
    assert adapter._lifecycle_events[1].sequence == 1  # noqa: SLF001


def test_explicit_stop_creates_exit_event(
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
    types = [e.event_type for e in adapter._lifecycle_events]  # noqa: SLF001
    assert PROCESS_EXITED in types
    assert SESSION_ENDED in types


def test_explicit_stop_creates_session_ended_event(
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


def test_explicit_stop_order_exact(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_session_ended_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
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
    assert adapter._lifecycle_events[-1].payload == {"session_id": "session-1"}  # noqa: SLF001


def test_stop_sets_session_started_false(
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
    assert adapter._session_started is False  # noqa: SLF001


def test_stop_twice_no_duplicate_session_ended(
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
    assert len([e for e in adapter._lifecycle_events if e.event_type == SESSION_ENDED]) == 1  # noqa: SLF001


def test_stop_no_process_unstarted_no_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(running=True))
    adapter.start()
    adapter.stop()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter._session_started = False  # noqa: SLF001
    adapter.stop()
    assert adapter._lifecycle_events == []  # noqa: SLF001


def test_stop_no_process_started_session_creates_session_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(running=True))
    adapter.start()
    adapter.stop()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter._session_started = True  # noqa: SLF001
    adapter.stop()
    assert [e.event_type for e in adapter._lifecycle_events] == [SESSION_ENDED]  # noqa: SLF001


def test_process_exit_creation_failure_no_session_ended(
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


def test_session_end_creation_failure_appends_neither(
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
        if event_type == SESSION_ENDED:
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


def test_stop_clears_session_flag_on_terminate_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        fail_on_terminate=True,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.stop()
    assert adapter._session_started is False  # noqa: SLF001


def test_successful_stop_clears_pending_commands_session(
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
    adapter.submit(_make_command())
    adapter.stop()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_natural_exit_emits_session_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    types = [e.event_type for e in events]
    assert PROCESS_EXITED in types
    assert SESSION_ENDED in types


def test_natural_exit_final_order_exact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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


def test_natural_exit_session_ended_final(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    assert events[-1].event_type == SESSION_ENDED


def test_natural_exit_sets_session_flag_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    adapter.poll()
    assert adapter._session_started is False  # noqa: SLF001


def test_natural_exit_clears_process_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    adapter.poll()
    assert adapter.process is None


def test_natural_exit_clears_pending_commands_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    adapter.submit(_make_command())
    fake._running = False  # noqa: SLF001
    adapter.poll()
    assert adapter._pending_commands == {}  # noqa: SLF001


def test_repeated_poll_no_repeat_session_ended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    adapter.poll()
    assert adapter.poll() == []


def test_natural_exit_stdout_precedes_session_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["hello\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types.index(SESSION_ENDED) > types.index(OUTPUT_STDOUT)


def test_natural_exit_stderr_precedes_session_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream(["boom\n"]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    types = [e.event_type for e in events]
    assert types.index(SESSION_ENDED) > types.index(OUTPUT_STDERR)


def test_natural_exit_completion_precedes_session_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=3,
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
    types = [e.event_type for e in events]
    assert types.index(SESSION_ENDED) > types.index(COMMAND_COMPLETED)


def test_process_exit_failure_preserves_session_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == PROCESS_EXITED:
            raise RuntimeError("factory failed")
        return original_create(event_type, *args, **kwargs)

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.poll()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    assert adapter._session_started is True  # noqa: SLF001


def test_session_end_failure_preserves_session_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == SESSION_ENDED:
            raise RuntimeError("factory failed")
        return original_create(event_type, *args, **kwargs)

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.poll()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    assert adapter._session_started is True  # noqa: SLF001


def test_lifecycle_failure_restores_pending_start_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=3,
        stdin=_FakeStdin(),
        stdout=_FakeStream(["hello\n"]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    original_create = adapter.event_factory.create

    def failing_create(
        event_type: str, *args: object, **kwargs: object
    ) -> PeepEvent:
        if event_type == PROCESS_EXITED:
            raise RuntimeError("factory failed")
        return original_create(event_type, *args, **kwargs)

    monkeypatch.setattr(adapter.event_factory, "create", failing_create)
    try:
        adapter.poll()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_full_lifecycle_order(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    fake = _FakeProcess(
        running=True,
        pid=9001,
        exit_code=0,
        stdin=_FakeStdin(),
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "hello\n",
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
        OUTPUT_STDOUT,
        COMMAND_COMPLETED,
        PROCESS_EXITED,
        SESSION_ENDED,
    ]


def test_start_pair_sequences_consecutive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter_with_process(monkeypatch, _FakeProcess(pid=9001))
    adapter.start()
    assert adapter._lifecycle_events[1].sequence - adapter._lifecycle_events[0].sequence == 1  # noqa: SLF001


def test_end_pair_sequences_consecutive(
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
    assert adapter._lifecycle_events[1].sequence - adapter._lifecycle_events[0].sequence == 1  # noqa: SLF001


def test_all_lifecycle_sequences_monotonic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    sequences = [e.sequence for e in events]
    assert sequences == sorted(sequences)
    assert len(set(sequences)) == len(sequences)


def test_session_payloads_no_process_fields(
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
    session_start = adapter._lifecycle_events[0]  # noqa: SLF001
    assert "process_id" not in session_start.payload
    assert "exit_code" not in session_start.payload
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    session_end = adapter._lifecycle_events[-1]  # noqa: SLF001
    assert "process_id" not in session_end.payload
    assert "exit_code" not in session_end.payload


def test_process_payloads_unchanged(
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
    assert adapter._lifecycle_events[1].payload == {"process_id": 9001}  # noqa: SLF001
    adapter._lifecycle_events.clear()  # noqa: SLF001
    adapter.stop()
    assert adapter._lifecycle_events[0].payload == {  # noqa: SLF001
        "process_id": 9001,
        "exit_code": 0,
    }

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
