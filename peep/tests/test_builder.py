from __future__ import annotations

import io
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path

import pytest

import peep
import peep.opencode_adapter
import peep.tool_worker
from peep.builder import BuilderSession
from peep.builders import get_builder
from peep.command import PeepCommand
from peep.events import (
    COMMAND_COMPLETED,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PROCESS_EXITED,
)
from peep.factory import EventFactory
from peep.store import EventStore

_PACKAGE_DIR = os.path.dirname(peep.tool_worker.__file__)


class _FakeSession:
    session_id = "session-1"


class _FakeAdapter:
    def __init__(self, session, event_factory) -> None:
        self.session = session
        self._factory = event_factory
        self.started = False
        self.stopped = False
        self.submitted = None
        self._stdout = []
        self._stderr = []
        self._exit_code = 0

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def is_running(self) -> bool:
        return True

    def submit(self, command) -> None:
        self.submitted = command
        self._stdout = [self._factory.create(OUTPUT_STDOUT, payload={"text": "out\n"})]
        self._stderr = [
            self._factory.create(OUTPUT_STDERR, payload={"text": "err\n"})
        ]
        self._exit_code = self._factory.create(
            COMMAND_COMPLETED,
            payload={"command_id": command.command_id, "exit_code": 3},
        )

    def poll(self):
        if self._stdout or self._stderr:
            events = self._stdout + self._stderr + [self._exit_code]
            self._stdout = []
            self._stderr = []
            return events
        return []


def _make_builder() -> tuple[BuilderSession, _FakeAdapter]:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FakeAdapter(_FakeSession(), factory)
    return BuilderSession(adapter), adapter


def test_constructor_stores_adapter() -> None:
    builder, adapter = _make_builder()
    assert builder.adapter is adapter


def test_run_contract_starts_adapter() -> None:
    builder, adapter = _make_builder()
    builder.run_contract("status")
    assert adapter.started is True


def test_run_contract_submits_command() -> None:
    builder, adapter = _make_builder()
    builder.run_contract("status")
    assert adapter.submitted is not None
    assert adapter.submitted.command_text == "status"


def test_run_contract_routes_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    builder, _ = _make_builder()
    builder.run_contract("status")
    assert capsys.readouterr().out == "out\n"


def test_run_contract_routes_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    builder, _ = _make_builder()
    builder.run_contract("status")
    assert capsys.readouterr().err == "err\n"


def test_run_contract_returns_exit_code() -> None:
    builder, _ = _make_builder()
    result = builder.run_contract("status")
    assert result.exit_code == 3


def test_run_contract_stops_adapter() -> None:
    builder, adapter = _make_builder()
    builder.run_contract("status")
    assert adapter.stopped is True


def test_run_text_delegates_correctly() -> None:
    builder, adapter = _make_builder()
    builder.run_text("status")
    assert adapter.submitted is not None
    assert adapter.submitted.command_text == "status"


def test_run_file_reads_utf8(tmp_path: Path) -> None:
    path = tmp_path / "contract.md"
    contents = "build this\nsecond line\n"
    path.write_text(contents, encoding="utf-8")
    builder, adapter = _make_builder()
    builder.run_file(path)
    assert adapter.submitted.command_text == contents


def test_run_file_forwards_exact_contents(tmp_path: Path) -> None:
    path = tmp_path / "contract.txt"
    contents = "  indented  \n\twith tab\nunicode: \u00e9\n"
    path.write_text(contents, encoding="utf-8")
    builder, adapter = _make_builder()
    builder.run_file(path)
    assert adapter.submitted.command_text == contents


def test_package_export_references_canonical_builder() -> None:
    assert peep.BuilderSession is BuilderSession


def test_cli_build_invalid_adapter(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.cli import main

    assert main(["build", "--adapter", "nope", "--file", "x.md"]) == 1
    assert "unknown adapter: nope" in capsys.readouterr().err


def test_cli_build_missing_file(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.cli import main

    assert main(["build", "--adapter", "git", "--file", "missing.md"]) == 1
    assert "file not found: missing.md" in capsys.readouterr().err


def test_cli_build_executes_contract(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    from peep.cli import ADAPTERS, main

    contract = tmp_path / "contract.md"
    contract.write_text("build this\n", encoding="utf-8")

    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    stdout_event = factory.create(OUTPUT_STDOUT, payload={"text": "built\n"})

    class FakeAdapter:
        def __init__(self, session, event_factory):
            self.session = session
            self._factory = event_factory
            self.submitted = None
            self._consumed = False

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

        def submit(self, command) -> None:
            self.submitted = command

        def poll(self):
            if self._consumed:
                return []
            self._consumed = True
            return [
                stdout_event,
                self._factory.create(
                    COMMAND_COMPLETED,
                    payload={
                        "command_id": self.submitted.command_id,
                        "exit_code": 5,
                    },
                ),
            ]

    monkeypatch.setitem(ADAPTERS, "git", FakeAdapter)
    assert main(["build", "--adapter", "git", "--file", "contract.md"]) == 5
    assert capsys.readouterr().out == "built\n"


def _make_builder_with_sink(sink) -> tuple[BuilderSession, _FakeAdapter]:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FakeAdapter(_FakeSession(), factory)
    return BuilderSession(adapter, event_sink=sink), adapter


class _RouteRecorder:
    def __init__(self, target, log, tag) -> None:
        self._target = target
        self._log = log
        self._tag = tag

    def write(self, text) -> None:
        self._log.append(self._tag)
        self._target.write(text)

    def flush(self) -> None:
        self._target.flush()


class _SubmitFailsAdapter(_FakeAdapter):
    def submit(self, command) -> None:
        self.submitted = command
        raise RuntimeError("submit failed")


class _PollFailsAdapter(_FakeAdapter):
    def poll(self):
        raise RuntimeError("poll failed")


class _TerminatingAdapter(_FakeAdapter):
    def __init__(self, session, event_factory) -> None:
        super().__init__(session, event_factory)
        self._running = False

    def is_running(self) -> bool:
        return self._running

    def submit(self, command) -> None:
        self.submitted = command
        self._stdout = [
            self._factory.create(OUTPUT_STDOUT, payload={"text": "partial\n"})
        ]

    def poll(self):
        if self._stdout:
            events, self._stdout = self._stdout, []
            return events
        return []


class _DrainTrackingAdapter(_FakeAdapter):
    def __init__(self, session, event_factory) -> None:
        super().__init__(session, event_factory)
        self.polls_after_stop = 0

    def is_running(self) -> bool:
        return True

    def poll(self):
        if self.stopped:
            self.polls_after_stop += 1
            return []
        return super().poll()


class _DrainEventAdapter(_FakeAdapter):
    def __init__(self, session, event_factory) -> None:
        super().__init__(session, event_factory)
        self._drain = []

    def is_running(self) -> bool:
        return True

    def stop(self) -> None:
        self.stopped = True
        self._drain = [
            self._factory.create(PROCESS_EXITED, payload={"exit_code": 3})
        ]

    def poll(self):
        if self.stopped:
            events, self._drain = self._drain, []
            return events
        return super().poll()


class _StartFailsAdapter(_FakeAdapter):
    def start(self) -> None:
        self.started = True
        raise RuntimeError("start failed")


def test_one_argument_constructor_remains_valid() -> None:
    builder, adapter = _make_builder()
    assert builder.adapter is adapter
    assert builder._event_sink is None


def test_event_sink_is_optional() -> None:
    builder, _ = _make_builder()
    assert builder._event_sink is None


def test_event_sink_is_stored_when_provided() -> None:
    received = []
    sink = received.append
    builder, _ = _make_builder_with_sink(sink)
    assert builder._event_sink is sink


def test_event_sink_receives_stdout() -> None:
    received = []
    builder, _ = _make_builder_with_sink(received.append)
    builder.run_contract("status")
    assert any(
        e.event_type == OUTPUT_STDOUT and e.payload == {"text": "out\n"}
        for e in received
    )


def test_event_sink_receives_stderr() -> None:
    received = []
    builder, _ = _make_builder_with_sink(received.append)
    builder.run_contract("status")
    assert any(
        e.event_type == OUTPUT_STDERR and e.payload == {"text": "err\n"}
        for e in received
    )


def test_event_sink_receives_command_completed() -> None:
    received = []
    builder, _ = _make_builder_with_sink(received.append)
    builder.run_contract("status")
    assert any(e.event_type == COMMAND_COMPLETED for e in received)


def test_event_sink_receives_events_in_poll_order() -> None:
    received = []
    builder, _ = _make_builder_with_sink(received.append)
    builder.run_contract("status")
    assert [e.event_type for e in received] == [
        OUTPUT_STDOUT,
        OUTPUT_STDERR,
        COMMAND_COMPLETED,
    ]


def test_event_reaches_sink_before_stdout_routing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log = []
    builder, _ = _make_builder_with_sink(
        lambda event: log.append(("sink", event.event_type))
    )
    recorder = _RouteRecorder(io.StringIO(), log, "route-stdout")
    monkeypatch.setattr("peep.builder.sys.stdout", recorder)
    builder.run_contract("status")
    assert log.index(("sink", OUTPUT_STDOUT)) < log.index("route-stdout")


def test_event_reaches_sink_before_stderr_routing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    log = []
    builder, _ = _make_builder_with_sink(
        lambda event: log.append(("sink", event.event_type))
    )
    recorder = _RouteRecorder(io.StringIO(), log, "route-stderr")
    monkeypatch.setattr("peep.builder.sys.stderr", recorder)
    builder.run_contract("status")
    assert log.index(("sink", OUTPUT_STDERR)) < log.index("route-stderr")


def test_event_sink_exception_propagates() -> None:
    def boom(event: object) -> None:
        raise RuntimeError("persist failed")

    builder, adapter = _make_builder_with_sink(boom)
    with pytest.raises(RuntimeError, match="persist failed"):
        builder.run_contract("status")
    assert adapter.stopped is True


def test_submit_exception_still_stops_adapter() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _SubmitFailsAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    with pytest.raises(RuntimeError, match="submit failed"):
        builder.run_contract("status")
    assert adapter.stopped is True


def test_poll_exception_still_stops_adapter() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _PollFailsAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    with pytest.raises(RuntimeError, match="poll failed"):
        builder.run_contract("status")
    assert adapter.stopped is True


def test_premature_termination_raises_exact_error() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _TerminatingAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    with pytest.raises(
        RuntimeError, match="builder terminated before command completion"
    ):
        builder.run_contract("status")


def test_termination_detected_after_batch_recording() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _TerminatingAdapter(_FakeSession(), factory)
    received = []
    builder = BuilderSession(adapter, event_sink=received.append)
    with pytest.raises(
        RuntimeError, match="builder terminated before command completion"
    ):
        builder.run_contract("status")
    assert [e.event_type for e in received] == [OUTPUT_STDOUT]


def test_termination_does_not_synthesize_completion() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _TerminatingAdapter(_FakeSession(), factory)
    received = []
    builder = BuilderSession(adapter, event_sink=received.append)
    with pytest.raises(
        RuntimeError, match="builder terminated before command completion"
    ):
        builder.run_contract("status")
    assert COMMAND_COMPLETED not in [e.event_type for e in received]


def test_successful_execution_returns_canonical_result() -> None:
    builder, _ = _make_builder()
    result = builder.run_contract("status")
    assert result.exit_code == 3
    assert result.report == "out\n"
    assert result.completed is False
    assert result.blocked is False


def test_successful_execution_stops_adapter() -> None:
    builder, adapter = _make_builder()
    builder.run_contract("status")
    assert adapter.stopped is True


def test_cleanup_performs_one_lifecycle_drain_poll() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _DrainTrackingAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    builder.run_contract("status")
    assert adapter.polls_after_stop == 1


def test_lifecycle_drain_events_reach_sink() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _DrainEventAdapter(_FakeSession(), factory)
    received = []
    builder = BuilderSession(adapter, event_sink=received.append)
    builder.run_contract("status")
    assert received[-1].event_type == PROCESS_EXITED


def test_start_failure_does_not_call_stop() -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _StartFailsAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    with pytest.raises(RuntimeError, match="start failed"):
        builder.run_contract("status")
    assert adapter.stopped is False


def test_persistence_proof_real_store(tmp_path: Path) -> None:
    database = tmp_path / "events.db"
    store = EventStore(database)
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FakeAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter, event_sink=store.append_event)
    builder.run_contract("status")
    store.close()

    reloaded = EventStore(database)
    try:
        events = reloaded.read_session("session-1")
    finally:
        reloaded.close()
    stdout_events = [e for e in events if e.event_type == OUTPUT_STDOUT]
    assert len(stdout_events) == 1
    event = stdout_events[0]
    assert event.event_id
    assert event.event_type == OUTPUT_STDOUT
    assert event.session_id == "session-1"
    assert event.sequence == 0
    assert event.payload == {"text": "out\n"}


def _make_command(command_id: str = "cmd-1", text: str = "run") -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def test_contract_stdin_defaults_true() -> None:
    builder, _ = _make_builder()
    assert builder.contract_stdin is True


def test_run_contract_transports_exact_contract() -> None:
    builder, adapter = _make_builder()
    contract = "implement feature X\nwith exact detail"
    builder.run_contract(contract)
    assert adapter.submitted.command_text == contract


def test_contract_not_stripped() -> None:
    builder, adapter = _make_builder()
    contract = "  lead\n\ttrail  \n"
    builder.run_contract(contract)
    assert adapter.submitted.command_text == contract


def test_contract_delivered_via_stdin_not_command_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class _Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(args: list[str], **kwargs: object) -> _Result:
        captured["args"] = args
        captured["input"] = kwargs.get("input")
        captured["env"] = kwargs.get("env")
        return _Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    contract = "implement feature X\n  \tverify it  "
    command = _make_command(text=contract)
    packet = peep.opencode_adapter.OpenCodeAdapter._build_packet_line(command)
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(packet)
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/opencode"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(
            compile(
                peep.opencode_adapter._OPENCODE_WORKER,
                "<peep-opencode-worker>",
                "exec",
            ),
            {},
        )
    sys.stdin = sys.__stdin__
    assert captured["input"] == contract
    assert contract not in captured["args"]
    assert contract not in " ".join(captured["args"])
    assert captured["env"] is None


def test_contract_not_written_to_temporary_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    builder, adapter = _make_builder()
    builder.run_contract("implement feature X")
    assert adapter.submitted.command_text == "implement feature X"
    assert list(tmp_path.iterdir()) == []


def test_run_text_converges_on_canonical_transport() -> None:
    builder, adapter = _make_builder()
    contract = "  build this  \n"
    builder.run_text(contract)
    assert adapter.submitted.command_text == contract


def test_run_file_converges_on_canonical_transport(tmp_path: Path) -> None:
    path = tmp_path / "contract.txt"
    contents = "  build this  \n"
    path.write_text(contents, encoding="utf-8")
    builder, adapter = _make_builder()
    builder.run_file(path)
    assert adapter.submitted.command_text == contents


def test_registered_stdin_capable_builder_accepted() -> None:
    assert get_builder("opencode").contract_stdin is True
    builder, adapter = _make_builder()
    result = builder.run_contract("status")
    assert result.exit_code == 3
    assert adapter.started is True


def test_unsupported_builder_fails_before_launch() -> None:
    builder, adapter = _make_builder()
    builder = BuilderSession(adapter, contract_stdin=False)
    with pytest.raises(
        RuntimeError,
        match="builder does not support deterministic stdin contract transport",
    ):
        builder.run_contract("status")
    assert adapter.started is False


def test_unsupported_builder_failure_message_exact() -> None:
    builder, adapter = _make_builder()
    builder = BuilderSession(adapter, contract_stdin=False)
    try:
        builder.run_contract("status")
    except RuntimeError as exc:
        assert str(exc) == (
            "builder does not support deterministic stdin contract transport"
        )
    else:
        raise AssertionError("expected RuntimeError")


def test_unsupported_builder_does_not_start_subprocess() -> None:
    builder, adapter = _make_builder()
    builder = BuilderSession(adapter, contract_stdin=False)
    with pytest.raises(RuntimeError):
        builder.run_contract("status")
    assert adapter.started is False
    assert adapter.stopped is False


def test_ordinary_non_builder_adapter_unaffected() -> None:
    builder, adapter = _make_builder()
    result = builder.run_contract("status")
    assert result.exit_code == 3
    assert adapter.started is True
    assert adapter.stopped is True


class _FailureAdapter(_FakeAdapter):
    def submit(self, command) -> None:
        self.submitted = command
        self._stdout = []
        self._stderr = [
            self._factory.create(
                OUTPUT_STDERR,
                payload={"text": "PEEP worker execution failed: boom\n"},
            )
        ]
        self._exit_code = self._factory.create(
            COMMAND_COMPLETED,
            payload={"command_id": command.command_id, "exit_code": 1},
        )


def test_ocme051_failure_completion_preserved(
    capsys: pytest.CaptureFixture[str],
) -> None:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FailureAdapter(_FakeSession(), factory)
    builder = BuilderSession(adapter)
    result = builder.run_contract("status")
    assert result.exit_code == 1
    assert "PEEP worker execution failed: boom" in capsys.readouterr().err
