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
from peep.docker_compose_adapter import _DOCKER_COMPOSE_WORKER, DockerComposeAdapter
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
        source_type="docker",
        source_id="docker-compose-test",
    )


def _make_adapter() -> DockerComposeAdapter:
    return DockerComposeAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.docker_compose_adapter as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
    which: Any = None,
) -> DockerComposeAdapter:
    def fake_which(name: str) -> str | None:
        if which is not None:
            return which(name)
        if name == "docker":
            return "/usr/bin/docker"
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
) -> tuple[DockerComposeAdapter, _FakeStdin]:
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
    text: str = "ps",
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
        source_type="docker",
        source_id="docker-compose-test",
    )
    try:
        DockerComposeAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_target_executable_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: calls.append(name) or "/usr/bin/docker",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    assert "docker" in calls


def test_only_docker_discovered(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "docker":
            return "/usr/bin/docker"
        if name == "python3":
            return "/usr/bin/python3"
        return None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert "docker" in calls
    assert "docker-compose" not in calls


def test_docker_compose_never_discovered(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "docker":
            return "/usr/bin/docker"
        if name == "python3":
            return "/usr/bin/python3"
        return None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert "docker-compose" not in calls
    assert "docker-compose.exe" not in calls


def test_missing_target_executable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "Docker executable not found"


def test_python3_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "docker":
            return "/usr/bin/docker"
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
        if name == "docker":
            return "/usr/bin/docker"
        return "/usr/bin/python" if name == "python" else None

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert "python3" in calls
    assert "python" in calls
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/usr/bin/python"


def test_missing_python_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_which(name: str) -> str | None:
        if name == "docker":
            return "/usr/bin/docker"
        return None

    monkeypatch.setattr(shutil, "which", fake_which)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "Python executable not found"


def test_target_discovery_before_python(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []

    def fake_which(name: str) -> str | None:
        calls.append(name)
        if name == "docker":
            return "/usr/bin/docker"
        return "/usr/bin/python3"

    adapter = _adapter_with_process(monkeypatch, fake, which=fake_which)
    adapter.start()
    assert calls[0] == "docker"
    assert calls[1] == "python3"


def test_worker_launched_with_u(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert "-u" in fake.popen_args


def test_worker_launched_with_c(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert "-c" in fake.popen_args


def test_target_executable_passed_to_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert fake.popen_args is not None
    assert fake.popen_args[-1] == "/usr/bin/docker"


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


def test_start_queues_start_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert [e.event_type for e in adapter._lifecycle_events] == [  # noqa: SLF001
        SESSION_STARTED,
        PROCESS_STARTED,
    ]


def test_start_pair_order(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert adapter._lifecycle_events[0].event_type == SESSION_STARTED  # noqa: SLF001
    assert adapter._lifecycle_events[1].event_type == PROCESS_STARTED  # noqa: SLF001


def test_process_id_payload_exact(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(pid=9001)
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    assert adapter._lifecycle_events[1].payload == {"process_id": 9001}  # noqa: SLF001


def test_first_poll_drains_start_once(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_final_pair_order(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_valid_command_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)


def test_second_valid_command_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(command_id="cmd-2", text="config")
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)


def test_executable_prefix_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="docker ps")
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command_text must omit the docker compose executable"
    else:
        raise AssertionError("expected ValueError")


def test_docker_compose_prefix_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="docker-compose ps")
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command_text must omit the docker compose executable"
    else:
        raise AssertionError("expected ValueError")


def test_compose_prefix_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="compose ps")
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command_text must omit the docker compose executable"
    else:
        raise AssertionError("expected ValueError")


def test_quoted_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="ps --name 'hello world'")
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)


def test_malformed_quoting(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="--name 'unterminated")
    adapter, _ = _running_adapter(monkeypatch)
    try:
        adapter.submit(command)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_session_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(monkeypatch)
    command = PeepCommand(
        command_id="cmd-x",
        session_id="other",
        command_text="ps",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    try:
        adapter.submit(command)
    except ValueError as exc:
        assert str(exc) == "command session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


def test_duplicate_pending_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)
    try:
        adapter.submit(command)
    except RuntimeError as exc:
        assert str(exc) == "command already pending"
    else:
        raise AssertionError("expected RuntimeError")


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


def test_one_command_one_packet(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert len(stdin.written) == 1


def test_packet_ends_one_newline(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.written[0].endswith("\n")
    assert not stdin.written[0].endswith("\n\n")


def test_packet_transport_base64(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    base64.b64decode(stdin.written[0].rstrip("\n"))


def test_decoded_packet_valid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert isinstance(packet, dict)


def test_packet_exact_three_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert set(packet.keys()) == {
        "start_marker",
        "end_marker_base",
        "command_text",
    }


def test_packet_start_marker_canonical(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert packet["start_marker"] == encode_command_start("cmd-1")


def test_packet_end_marker_base_canonical(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert packet["end_marker_base"] == encode_command_end_prefix("cmd-1")


def test_command_text_round_trips(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "ps"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert packet["command_text"] == text


def test_multiline_command_text_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "ps\n  --flag value"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert packet["command_text"] == text


def test_unicode_command_text_round_trips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "ps '\u00e9\u4e2d'"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    packet = json.loads(
        base64.b64decode(stdin.written[0].rstrip("\n")).decode("utf-8")
    )
    assert packet["command_text"] == text


def test_raw_command_id_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "cmd-1" not in stdin.written[0]


def test_raw_command_text_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command(text="ps")
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert "ps" not in stdin.written[0]


def test_stdin_flushed_once(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    assert stdin.flush_count == 1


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


def test_worker_source_compiles() -> None:
    compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec")


def _encode_packet(start: str, end_base: str, command_text: str) -> str:
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": command_text,
    }
    return base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")


def test_worker_invokes_target_correctly(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    calls: list[list[str]] = []

    class _Result:
        returncode = 0
        stdout = "done\n"
        stderr = ""

    def fake_run(args: list[str], **_: object) -> _Result:
        calls.append(args)
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, "ps")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert calls == [["/usr/bin/docker", "compose", *"ps".split()]]


def test_worker_no_shell(monkeypatch: pytest.MonkeyPatch) -> None:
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
    line = _encode_packet(start, end_base, "ps")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert captured["kwargs"].get("shell", False) is False


def test_worker_empty_invokes_target_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    calls: list[list[str]] = []

    class _Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(args: list[str], **_: object) -> _Result:
        calls.append(args)
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, "")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert calls == [["/usr/bin/docker", "compose"]]


def test_worker_stdout_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    class _Result:
        returncode = 0
        stdout = "tool output\n"
        stderr = ""

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Result())
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, "ps")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "tool output" in out.getvalue()


def test_worker_stderr_forwarded(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import sys
    from contextlib import redirect_stderr, redirect_stdout

    class _Result:
        returncode = 1
        stdout = ""
        stderr = "error text\n"

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Result())
    start = encode_command_start("cmd-1")
    end_base = encode_command_end_prefix("cmd-1")
    line = _encode_packet(start, end_base, "ps")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "error text" in err.getvalue()


def test_worker_return_code_in_end_marker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
    line = _encode_packet(start, end_base, "ps")
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(line + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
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
        _encode_packet(start1, end1, "bad") + "\n"
        + _encode_packet(start2, end2, "ps") + "\n"
    )
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/docker"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(_DOCKER_COMPOSE_WORKER, "<peep-docker-worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert "ok" in out.getvalue()
    assert end2 + ":0" in out.getvalue()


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
        "command_text": "ps",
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


def test_zero_return_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_positive_return_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_negative_return_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_marker_lines_suppressed(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_ordinary_stdout_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["tool output\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["tool output\n"]


def test_stderr_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["warning text\n"]),
    )
    adapter.poll()
    assert adapter.read_stderr() == ["warning text\n"]


def test_blank_lines_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["\n"]),
    )
    adapter.poll()
    assert adapter.read_stdout() == ["\n"]


def test_boundary_output_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_repeated_poll_no_recreate(monkeypatch: pytest.MonkeyPatch) -> None:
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
    assert len(first) == 4
    assert adapter.poll() == []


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


def test_package_export_references_canonical_adapter() -> None:
    import peep

    assert peep.DockerComposeAdapter is DockerComposeAdapter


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
