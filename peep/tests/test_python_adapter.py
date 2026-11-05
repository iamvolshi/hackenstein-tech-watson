from __future__ import annotations

import base64
import json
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
from peep.python_adapter import _PYTHON_WORKER, PythonAdapter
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
        source_type="python",
        source_id="python-test",
    )


def _make_adapter() -> PythonAdapter:
    return PythonAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.python_adapter as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
    which: Any = None,
) -> PythonAdapter:
    def fake_which(name: str) -> str | None:
        if which is not None:
            return which(name)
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
) -> tuple[PythonAdapter, _FakeStdin]:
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
    text: str = "print(1 + 1)",
) -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def test_matching_factory_session_accepted() -> None:
    adapter = _make_adapter()
    assert adapter.session.session_id == "session-1"


def test_mismatched_factory_session_rejected() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id="other",
        source_type="python",
        source_id="python-test",
    )
    try:
        PythonAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_python3_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        return "/usr/bin/python3" if name == "python3" else None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert calls[0] == "python3"
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/usr/bin/python3"


def test_python_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        return "/usr/bin/python" if name == "python" else None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert "python3" in calls
    assert "python" in calls
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/usr/bin/python"


def test_missing_executable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "Python executable not found"


def test_launch_uses_u(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert "-u" in fake.popen_args


def test_launch_uses_c(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert "-c" in fake.popen_args


def test_launch_receives_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert _PYTHON_WORKER in fake.popen_args


def test_redirected_text_pipes(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    kwargs = fake.popen_kwargs or {}
    assert "stdin" not in kwargs
    assert "stdout" not in kwargs
    assert "stderr" not in kwargs
    assert "text" not in kwargs


def test_shell_false(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_start_lifecycle_order(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_first_poll_drains_lifecycle_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert [e.event_type for e in events] == [SESSION_STARTED, PROCESS_STARTED]
    assert adapter.poll() == []


def test_explicit_stop_final_pair(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_final_lifecycle_order(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=0,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert events[-2].event_type == PROCESS_EXITED
    assert events[-1].event_type == SESSION_ENDED


def test_repeated_stop_no_duplicates(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_poll_failure_restores_drained_lifecycle(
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


def test_one_command_writes_one_packet_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert len(stdin.written) == 1


def test_packet_line_ends_with_one_newline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.written[0].endswith("\n")
    assert not stdin.written[0].endswith("\n\n")


def test_packet_transport_is_base64(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    try:
        base64.b64decode(encoded)
    except Exception:
        raise AssertionError("transport is not base64") from None


def test_decoded_packet_is_valid_json_utf8(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    decoded = base64.b64decode(encoded).decode("utf-8")
    packet = json.loads(decoded)
    assert isinstance(packet, dict)


def test_packet_has_exact_three_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert set(packet.keys()) == {
        "start_marker",
        "end_marker_base",
        "command_text",
    }


def test_packet_start_marker_canonical(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["start_marker"] == encode_command_start("cmd-1")


def test_packet_end_marker_base_canonical(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["end_marker_base"] == encode_command_end_prefix("cmd-1")


def test_packet_command_text_round_trips(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="print('hello')")
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["command_text"] == "print('hello')"


def test_multiline_command_text_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "x = 1\ny = 2\nprint(x + y)"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["command_text"] == text


def test_unicode_command_text_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "print('\u00e9\u4e2d')"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["command_text"] == text


def test_quotes_backslashes_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "print('a\\'b\"\\\\c')"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    encoded = stdin.written[0].rstrip("\n")
    packet = json.loads(base64.b64decode(encoded).decode("utf-8"))
    assert packet["command_text"] == text


def test_raw_command_id_absent_from_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "cmd-1" not in stdin.written[0]


def test_raw_command_text_absent_from_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command(text="print('secret')")
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "secret" not in stdin.written[0]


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
        command_text="print(1)",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_invalid_command_propagates_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    invalid = _make_command(command_id="")
    try:
        adapter.submit(invalid)
    except ValueError as exc:
        assert str(exc) == "command_id must not be empty"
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
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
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
        stdout=_FakeStream([encode_command_start("cmd-1") + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
    assert observed[0].payload == {
        "command_id": "cmd-1",
        "command_text": "print(1 + 1)",
    }


def test_end_marker_emits_completed(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_completion_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 7) + "\n"]),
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
        stdout=_FakeStream([encode_command_end("cmd-1", 0) + "\n"]),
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
        stdout=_FakeStream([encode_command_end("cmd-1", 42) + "\n"]),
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
        stdout=_FakeStream([encode_command_end("cmd-1", -1) + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload["exit_code"] == -1


def test_markers_suppressed_from_raw_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    adapter.poll()
    assert adapter.read_stdout() == []


def test_markers_no_stdout_event(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    assert all(e.event_type != OUTPUT_STDOUT for e in events)


def test_unknown_boundary_raises(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_malformed_boundary_propagates_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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


def test_repeated_completed_boundary_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_end("cmd-1", 0) + "\n",
                encode_command_end("cmd-1", 0) + "\n",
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


def test_repeated_poll_no_recreate_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    first = adapter.poll()
    assert len([e for e in first if e.event_type == COMMAND_OBSERVED]) == 1
    assert adapter.poll() == []


def test_stdout_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["hello\n", "  spaced  \n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stdout() == lines


def test_stderr_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["Traceback (most recent call last):\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stderr() == lines


def test_blank_stdout_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["\n"]


def test_blank_stderr_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["\n"]


def test_stdout_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDOUT
    assert events[0].payload == {"text": "hello\n"}


def test_stderr_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDERR
    assert events[0].payload == {"text": "boom\n"}


def test_stdout_derived_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                "one\n",
                "two\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    stdout_events = [e for e in events if e.event_type == OUTPUT_STDOUT]
    assert [e.payload["text"] for e in stdout_events] == ["one\n", "two\n"]


def test_stderr_follows_stdout_derived(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        stderr=_FakeStream(["boom\n"]),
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
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 0) + "\n",
            ]
        ),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    adapter.poll()
    assert adapter.read_stdout() == []


def test_worker_source_compiles() -> None:
    compile(_PYTHON_WORKER, "<peep-worker>", "exec")


def _run_worker_commands(commands: list[str]) -> tuple[str, str]:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    stdin_lines = "\n".join(commands) + "\n"
    namespace = {
        "__name__": "__peep__",
        "__builtins__": __builtins__,
    }
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(stdin_lines)
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_PYTHON_WORKER, "<peep-worker>", "exec"), namespace)
    sys.stdin = sys.__stdin__
    return out.getvalue(), err.getvalue()


def test_worker_packet_decoding_restores_command_text() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": "print('decoded')",
    }
    line = base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    out, _ = _run_worker_commands([line])
    assert start in out
    assert "decoded" in out
    assert end_base + ":0" in out


def test_worker_emits_start_before_execution() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": "print('value')",
    }
    line = base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    out, _ = _run_worker_commands([line])
    assert out.index(start) < out.index("value")


def test_worker_emits_end_after_success() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": "print('value')",
    }
    line = base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    out, _ = _run_worker_commands([line])
    assert out.index("value") < out.index(end_base + ":0")


def test_worker_success_exit_code_zero() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": "pass",
    }
    line = base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    out, _ = _run_worker_commands([line])
    assert end_base + ":0" in out


def _encode_packet(start: str, end_base: str, command_text: str) -> str:
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": command_text,
    }
    return base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


def test_worker_persistent_namespace_variables() -> None:
    start1 = encode_command_start("cmd-1")
    end1 = encode_command_end_prefix("cmd-1")
    start2 = encode_command_start("cmd-2")
    end2 = encode_command_end_prefix("cmd-2")
    out, _ = _run_worker_commands(
        [
            _encode_packet(start1, end1, "value = 42"),
            _encode_packet(start2, end2, "print(value)"),
        ]
    )
    assert "42" in out


def test_worker_persistent_namespace_functions() -> None:
    start1 = encode_command_start("cmd-1")
    end1 = encode_command_end_prefix("cmd-1")
    start2 = encode_command_start("cmd-2")
    end2 = encode_command_end_prefix("cmd-2")
    out, _ = _run_worker_commands(
        [
            _encode_packet(
                start1,
                end1,
                "def greet(name):\n    return f'hello {name}'",
            ),
            _encode_packet(start2, end2, "print(greet('PEEP'))"),
        ]
    )
    assert "hello PEEP" in out


def test_worker_exception_traceback_to_stderr() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, err = _run_worker_commands(
        [_encode_packet(start, end_base, "raise ValueError('boom')")]
    )
    assert "Traceback" in err
    assert end_base + ":1" in out


def test_worker_exception_exit_code_one() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, "raise ValueError('boom')")]
    )
    assert end_base + ":1" in out


def test_worker_failure_does_not_terminate() -> None:
    start1 = encode_command_start("cmd-1")
    end1 = encode_command_end_prefix("cmd-1")
    start2 = encode_command_start("cmd-2")
    end2 = encode_command_end_prefix("cmd-2")
    out, err = _run_worker_commands(
        [
            _encode_packet(start1, end1, "raise ValueError('boom')"),
            _encode_packet(start2, end2, "print('after')"),
        ]
    )
    assert "after" in out
    assert end2 + ":0" in out


def test_worker_system_exit_none_zero() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, "raise SystemExit")]
    )
    assert end_base + ":0" in out


def test_worker_integer_system_exit_preserved() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, "raise SystemExit(7)")]
    )
    assert end_base + ":7" in out


def test_worker_non_integer_system_exit_one() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, "raise SystemExit('bye')")]
    )
    assert end_base + ":1" in out


def test_worker_system_exit_does_not_terminate() -> None:
    start1 = encode_command_start("cmd-1")
    end1 = encode_command_end_prefix("cmd-1")
    start2 = encode_command_start("cmd-2")
    end2 = encode_command_end_prefix("cmd-2")
    out, _ = _run_worker_commands(
        [
            _encode_packet(start1, end1, "raise SystemExit(3)"),
            _encode_packet(start2, end2, "print('alive')"),
        ]
    )
    assert "alive" in out


def test_worker_unicode_output_preserved() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, "print('\u00e9\u4e2d')")]
    )
    assert "\u00e9\u4e2d" in out


def test_worker_multiline_source_compiles_exec() -> None:
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    source = "x = 1\ny = 2\nprint(x + y)"
    out, _ = _run_worker_commands(
        [_encode_packet(start, end_base, source)]
    )
    assert "3" in out
    assert end_base + ":0" in out


def test_adapter_satisfies_execution_adapter() -> None:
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
        event = factory.create(OUT, payload={"text": "hello\n"})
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
        event = factory.create(OUT, payload={"text": "hello\n"})
        store.append_event(event)
        replay = EventReplay(store)
        replayed = list(replay.events())
        assert len(replayed) == 1
        assert replayed[0].payload == {"text": "hello\n"}
    finally:
        store.close()


def test_persisted_events_visible_subscription(tmp_path: Path) -> None:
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


def test_persisted_events_dispatch_watch(tmp_path: Path) -> None:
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


def test_package_export_references_canonical_adapter() -> None:
    import peep

    assert peep.PythonAdapter is PythonAdapter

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
