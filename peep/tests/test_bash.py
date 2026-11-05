from __future__ import annotations

import base64
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from peep.bash import BashAdapter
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
        source_type="bash",
        source_id="bash-test",
    )


def _make_adapter() -> BashAdapter:
    return BashAdapter(_make_session(), _make_factory())


def _patch_popen(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> None:
    def fake_factory(*args: Any, **kwargs: Any) -> _FakeProcess:
        fake.popen_args = list(args[0]) if args else None
        fake.popen_kwargs = dict(kwargs)
        return fake

    import peep.bash as _adapter_module

    monkeypatch.setattr(_adapter_module, "ProcessIO", fake_factory)



def _running_adapter(
    monkeypatch: pytest.MonkeyPatch,
    stdout: _FakeStream | None = None,
    stderr: _FakeStream | None = None,
    stdin: _FakeStdin | None = None,
    keep_lifecycle: bool = False,
) -> tuple[BashAdapter, _FakeStdin]:
    if stdin is None:
        stdin = _FakeStdin()
    fake = _FakeProcess(running=True, stdin=stdin, stdout=stdout, stderr=stderr)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: "/bin/bash",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    if not keep_lifecycle:
        adapter._lifecycle_events.clear()  # noqa: SLF001
    return adapter, stdin


def _adapter_with_process(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeProcess,
) -> BashAdapter:
    monkeypatch.setattr(
        shutil,
        "which",
        lambda _name: "/bin/bash",
    )
    _patch_popen(monkeypatch, fake)
    return _make_adapter()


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


def test_bash_executable_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess()
    calls: list[str] = []
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: calls.append(name) or "/bin/bash",
    )
    _patch_popen(monkeypatch, fake)
    adapter = _make_adapter()
    adapter.start()
    assert "bash" in calls
    assert fake.popen_args is not None
    assert fake.popen_args[0] == "/bin/bash"


def test_bash_executable_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    adapter = _make_adapter()
    with pytest.raises(FileNotFoundError) as exc:
        adapter.start()
    assert str(exc.value) == "Bash executable not found"


def test_session_identity_mismatch_raises() -> None:
    session = _make_session()
    factory = EventFactory(
        session_id="other",
        source_type="bash",
        source_id="bash-test",
    )
    try:
        BashAdapter(session, factory)
    except ValueError as exc:
        assert str(exc) == "event factory session does not match adapter session"
    else:
        raise AssertionError("expected ValueError")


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


def test_wrapper_uses_bash_syntax(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    wrapper = stdin.written[0]
    assert "printf" in wrapper
    assert "base64 -d" in wrapper
    assert encode_command_start("cmd-1") in wrapper
    assert encode_command_end_prefix("cmd-1") in wrapper
    assert "echo hello" not in wrapper
    assert wrapper.endswith("\n")


def test_wrapper_encodes_command_text(monkeypatch: pytest.MonkeyPatch) -> None:
    text = "echo 'a b' && echo done"
    command = _make_command(text=text)
    adapter, stdin = _running_adapter(monkeypatch)
    adapter.submit(command)
    wrapper = stdin.written[0]
    expected = base64.b64encode(text.encode("utf-8")).decode("ascii")
    assert expected in wrapper
    assert text not in wrapper


def test_stdout_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["hello\n", "  spaced  \n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stdout() == lines


def test_stderr_preserved_exactly(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["bash: command not found\n"]
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(list(lines)),
    )
    adapter.poll()
    assert adapter.read_stderr() == lines


def test_stdout_event_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream(["hello\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDOUT
    assert events[0].payload == {"text": "hello\n"}


def test_stderr_event_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter, _ = _running_adapter(
        monkeypatch,
        stderr=_FakeStream(["boom\n"]),
    )
    events = adapter.poll()
    assert events[0].event_type == OUTPUT_STDERR
    assert events[0].payload == {"text": "boom\n"}


def test_observed_event_payload(monkeypatch: pytest.MonkeyPatch) -> None:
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
        "command_text": "echo hello",
    }


def test_completed_event_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(
        monkeypatch,
        stdout=_FakeStream([encode_command_end("cmd-1", 3) + "\n"]),
        keep_lifecycle=True,
    )
    adapter.submit(command)
    events = adapter.poll()
    completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
    assert completed[0].payload == {"command_id": "cmd-1", "exit_code": 3}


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


def test_natural_exit_events(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProcess(
        running=False,
        pid=9001,
        exit_code=7,
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    adapter = _adapter_with_process(monkeypatch, fake)
    adapter.start()
    events = adapter.poll()
    assert events[-2].event_type == PROCESS_EXITED
    assert events[-1].event_type == SESSION_ENDED
    assert events[-2].payload == {"process_id": 9001, "exit_code": 7}


def test_explicit_stop_events(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_duplicate_command_id_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    command = _make_command()
    adapter, _ = _running_adapter(monkeypatch)
    adapter.submit(command)
    try:
        adapter.submit(command)
    except RuntimeError as exc:
        assert str(exc) == "command already pending"
    else:
        raise AssertionError("expected RuntimeError")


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


def test_replay_compatibility(tmp_path: Path) -> None:
    from peep.events import COMMAND_OBSERVED as CMD_OBS
    from peep.replay import EventReplay
    from peep.store import EventStore

    store = EventStore(tmp_path / "events.db")
    try:
        factory = EventFactory(
            session_id="session-1",
            source_type="bash",
            source_id="bash-test",
        )
        event = factory.create(CMD_OBS, payload={"text": "hello\n"})
        store.append_event(event)
        replay = EventReplay(store)
        replayed = list(replay.events())
        assert len(replayed) == 1
        assert replayed[0].payload == {"text": "hello\n"}
    finally:
        store.close()


def test_watch_compatibility(tmp_path: Path) -> None:
    from peep.events import OUTPUT_STDOUT as OUT
    from peep.store import EventStore
    from peep.subscription import EventSubscription
    from peep.watch import EventWatch

    store = EventStore(tmp_path / "events.db")
    try:
        factory = EventFactory(
            session_id="session-1",
            source_type="bash",
            source_id="bash-test",
        )
        store.append_event(factory.create(OUT, payload={"text": "hi\n"}))
        watch = EventWatch(EventSubscription(store))
        calls: list[PeepEvent] = []
        result = watch.run(calls.append)
        assert result == 1
        assert calls[0].payload == {"text": "hi\n"}
    finally:
        store.close()


def test_package_export(tmp_path: Path) -> None:
    import peep

    assert peep.BashAdapter is BashAdapter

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
