from __future__ import annotations

import base64
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from typing import Any

import pytest

import peep.tool_worker
from peep.boundary import encode_command_end, encode_command_start
from peep.command import PeepCommand
from peep.events import COMMAND_COMPLETED, COMMAND_OBSERVED, OUTPUT_STDERR
from peep.factory import EventFactory
from peep.session import SESSION_STATE_CREATED, PeepSession
from peep.tool_worker import WORKER_FAILURE_PREFIX, run_tool_command

_PACKAGE_DIR = os.path.dirname(peep.tool_worker.__file__)

_TOOL_WORKER_ADAPTERS = [
    ("peep.aider_adapter", "_AIDER_WORKER"),
    ("peep.amp_adapter", "_AMP_WORKER"),
    ("peep.aws_adapter", "_AWS_WORKER"),
    ("peep.azure_adapter", "_AZURE_WORKER"),
    ("peep.cargo_adapter", "_CARGO_WORKER"),
    ("peep.claude_code_adapter", "_CLAUDE_CODE_WORKER"),
    ("peep.cmake_adapter", "_CMAKE_WORKER"),
    ("peep.codex_adapter", "_CODEX_WORKER"),
    ("peep.cursor_adapter", "_CURSOR_WORKER"),
    ("peep.docker_adapter", "_DOCKER_WORKER"),
    ("peep.docker_compose_adapter", "_DOCKER_COMPOSE_WORKER"),
    ("peep.dotnet_adapter", "_DOTNET_WORKER"),
    ("peep.gcloud_adapter", "_GCLOUD_WORKER"),
    ("peep.gemini_cli_adapter", "_GEMINI_CLI_WORKER"),
    ("peep.git_adapter", "_GIT_WORKER"),
    ("peep.go_adapter", "_GO_WORKER"),
    ("peep.gradle_adapter", "_GRADLE_WORKER"),
    ("peep.helm_adapter", "_HELM_WORKER"),
    ("peep.java_adapter", "_JAVA_WORKER"),
    ("peep.just_adapter", "_JUST_WORKER"),
    ("peep.kubectl_adapter", "_KUBECTL_WORKER"),
    ("peep.make_adapter", "_MAKE_WORKER"),
    ("peep.maven_adapter", "_MAVEN_WORKER"),
    ("peep.npm_adapter", "_NPM_WORKER"),
    ("peep.opencode_adapter", "_OPENCODE_WORKER"),
    ("peep.pip_adapter", "_PIP_WORKER"),
    ("peep.pnpm_adapter", "_PNPM_WORKER"),
    ("peep.podman_adapter", "_PODMAN_WORKER"),
    ("peep.ssh_adapter", "_SSH_WORKER"),
    ("peep.task_adapter", "_TASK_WORKER"),
    ("peep.uv_adapter", "_UV_WORKER"),
    ("peep.vercel_adapter", "_VERCEL_WORKER"),
    ("peep.wrangler_adapter", "_WRANGLER_WORKER"),
    ("peep.yarn_adapter", "_YARN_WORKER"),
    ("peep.vscode_terminal", "_VSCODE_WORKER"),
]


class _Completed:
    def __init__(
        self,
        returncode: int = 0,
        stdout: str = "",
        stderr: str = "",
    ) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class _FakeStdin:
    def __init__(self) -> None:
        self.written: list[str] = []

    def write(self, text: str) -> int:
        self.written.append(text)
        return len(text)

    def flush(self) -> None:
        pass


class _FakeStream:
    def __init__(self, lines: list[str]) -> None:
        self._lines = list(lines)

    def readline(self) -> str:
        if not self._lines:
            return ""
        return self._lines.pop(0)

    def read_available(self) -> list[str]:
        result = self._lines
        self._lines = []
        return result


class _FakeProcess:
    def __init__(
        self,
        stdin: _FakeStdin | None = None,
        stdout: _FakeStream | None = None,
        stderr: _FakeStream | None = None,
        pid: int = 9001,
    ) -> None:
        self.pid = pid
        self.stdin = stdin
        self.stdout = stdout
        self.stderr = stderr
        self._running = True

    def poll(self) -> int | None:
        if self._running:
            return None
        return 0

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
        self._running = False
        return 0

    def close_pipes(self) -> None:
        pass


def _encode_packet(start: str, end_base: str, command_text: str) -> str:
    packet = {
        "start_marker": start,
        "end_marker_base": end_base,
        "command_text": command_text,
    }
    return base64.b64encode(
        json.dumps(packet, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).decode("ascii")


def _make_session() -> PeepSession:
    return PeepSession(
        session_id="session-1",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        last_activity_at=datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
        state=SESSION_STATE_CREATED,
    )


def _make_factory(source_type: str) -> EventFactory:
    return EventFactory(
        session_id="session-1",
        source_type=source_type,
        source_id="tool-test",
    )


def _make_command(command_id: str = "cmd-1", text: str = "run") -> PeepCommand:
    return PeepCommand(
        command_id=command_id,
        session_id="session-1",
        command_text=text,
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def test_success_returns_actual_exit_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: _Completed(returncode=5)
    )
    assert run_tool_command(["tool", "status"]) == 5


def test_zero_remains_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: _Completed(returncode=0)
    )
    assert run_tool_command(["tool"]) == 0


def test_non_zero_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: _Completed(returncode=127)
    )
    assert run_tool_command(["tool", "missing"]) == 127


def test_launch_failure_resolves_to_one(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise FileNotFoundError("executable missing")

    monkeypatch.setattr(subprocess, "run", fail)
    assert run_tool_command(["nope"]) == 1


def test_failure_diagnostic_uses_exact_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    err = io.StringIO()
    run_tool_command(["nope"], stderr=err)
    assert err.getvalue().startswith("PEEP worker execution failed: ")
    assert err.getvalue().startswith(WORKER_FAILURE_PREFIX)


def test_failure_diagnostic_goes_to_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    out = io.StringIO()
    err = io.StringIO()
    result = run_tool_command(["nope"], stdout=out, stderr=err)
    assert result == 1
    assert out.getvalue() == ""
    assert WORKER_FAILURE_PREFIX in err.getvalue()


def test_failure_emits_no_traceback(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    err = io.StringIO()
    run_tool_command(["nope"], stderr=err)
    value = err.getvalue()
    assert "Traceback" not in value
    assert "line " not in value


def test_success_produces_no_worker_failure_diagnostic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: _Completed(returncode=0)
    )
    err = io.StringIO()
    run_tool_command(["tool"], stderr=err)
    assert err.getvalue() == ""


def test_ordinary_stdout_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: _Completed(returncode=0, stdout="M file.txt\n"),
    )
    out = io.StringIO()
    run_tool_command(["tool"], stdout=out)
    assert out.getvalue() == "M file.txt\n"


def test_ordinary_stderr_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: _Completed(returncode=1, stderr="fatal: nope\n"),
    )
    err = io.StringIO()
    run_tool_command(["tool"], stderr=err)
    assert err.getvalue() == "fatal: nope\n"


def test_failure_does_not_become_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    err = io.StringIO()
    result = run_tool_command(["nope"], stderr=err)
    assert result == 1
    assert "Traceback" not in err.getvalue()


def test_keyboard_interrupt_not_converted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_ki(*_: object, **__: object) -> Any:
        raise KeyboardInterrupt()

    monkeypatch.setattr(subprocess, "run", raise_ki)
    with pytest.raises(KeyboardInterrupt):
        run_tool_command(["tool"])


def test_system_exit_not_converted(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_se(*_: object, **__: object) -> Any:
        raise SystemExit(3)

    monkeypatch.setattr(subprocess, "run", raise_se)
    with pytest.raises(SystemExit):
        run_tool_command(["tool"])


def _input_capturing_fake(record: dict[str, Any]) -> Any:
    def fake_run(args: list[str], **kwargs: object) -> _Completed:
        record["args"] = args
        record["input"] = kwargs.get("input")
        return _Completed(returncode=0)

    return fake_run


def test_input_none_preserves_ordinary_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    result = run_tool_command(["tool", "status"], input_text=None)
    assert result == 0
    assert record["input"] is None
    assert record["args"] == ["tool", "status"]


def test_input_text_passed_to_subprocess_stdin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    run_tool_command(["tool"], input_text="build the feature")
    assert record["input"] == "build the feature"


def test_empty_string_distinct_from_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs: list[object] = []

    def capture(value: list[object]) -> Any:
        def fake_run(*_args: object, **kwargs: object) -> _Completed:
            value.append(kwargs.get("input"))
            return _Completed()

        return fake_run

    monkeypatch.setattr(subprocess, "run", capture(inputs))
    run_tool_command(["tool"], input_text=None)
    run_tool_command(["tool"], input_text="")
    assert inputs == [None, ""]


def test_multiline_input_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    contract = "first line\nsecond line\nthird line"
    run_tool_command(["tool"], input_text=contract)
    assert record["input"] == contract


def test_capitalization_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    run_tool_command(["tool"], input_text="Refactor The CodeBase")
    assert record["input"] == "Refactor The CodeBase"


def test_punctuation_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    contract = "hello, world! (?) [x]; 'y'"
    run_tool_command(["tool"], input_text=contract)
    assert record["input"] == contract


def test_leading_whitespace_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    run_tool_command(["tool"], input_text="   indented")
    assert record["input"] == "   indented"


def test_trailing_whitespace_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    run_tool_command(["tool"], input_text="trailing   \t")
    assert record["input"] == "trailing   \t"


def test_crlf_lf_text_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    contract = "A\r\nB\nC"
    run_tool_command(["tool"], input_text=contract)
    assert record["input"] == contract


def test_no_newline_appended(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    run_tool_command(["tool"], input_text="exact text")
    assert record["input"] == "exact text"


def test_utf8_contract_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    record: dict[str, Any] = {}
    monkeypatch.setattr(subprocess, "run", _input_capturing_fake(record))
    contract = "h\u00e9llo w\u00f6rld \u00e9\u4e2d\u6587"
    run_tool_command(["tool"], input_text=contract)
    assert record["input"] == contract


def test_stdin_reaches_eof_after_input(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(*_args: object, **kwargs: object) -> _Completed:
        captured.update(kwargs)
        return _Completed()

    monkeypatch.setattr(subprocess, "run", fake_run)
    run_tool_command(["tool"], input_text="contract")
    assert captured["input"] == "contract"
    assert "stdin" not in captured


def test_input_exit_code_preserved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: _Completed(returncode=9)
    )
    assert run_tool_command(["tool"], input_text="x") == 9


def test_input_launch_failure_returns_one(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    assert run_tool_command(["tool"], input_text="x") == 1


def test_input_launch_failure_diagnostic_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> Any:
        raise OSError("boom")

    monkeypatch.setattr(subprocess, "run", fail)
    err = io.StringIO()
    run_tool_command(["tool"], input_text="x", stderr=err)
    assert WORKER_FAILURE_PREFIX in err.getvalue()
    assert "Traceback" not in err.getvalue()


def test_no_tool_worker_adapter_uses_raw_subprocess_run() -> None:
    for module_name, _worker_attr in _TOOL_WORKER_ADAPTERS:
        filename = module_name.rsplit(".", 1)[-1] + ".py"
        src_path = os.path.join(_PACKAGE_DIR, filename)
        with open(src_path, encoding="utf-8") as handle:
            src = handle.read()
        assert "subprocess.run(" not in src, module_name
        assert "run_tool_command(" in src, module_name


def test_every_tool_worker_emits_marker_on_launch_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module_name, worker_attr in _TOOL_WORKER_ADAPTERS:
        module = importlib.import_module(module_name)
        worker = getattr(module, worker_attr)
        calls: list[list[str]] = []

        def _raising_fake_run(record: list[list[str]]) -> Any:
            def fake_run(args: list[str], **_: object) -> Any:
                record.append(args)
                raise OSError("executable missing")

            return fake_run

        monkeypatch.setattr(subprocess, "run", _raising_fake_run(calls))
        start1 = encode_command_start("cmd-1")
        end1 = encode_command_end("cmd-1", 0)[:-2]
        start2 = encode_command_start("cmd-2")
        end2 = encode_command_end("cmd-2", 0)[:-2]
        out = io.StringIO()
        err = io.StringIO()
        sys.stdin = io.StringIO(
            _encode_packet(start1, end1, "status")
            + "\n"
            + _encode_packet(start2, end2, "status")
            + "\n"
        )
        sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/tool"]
        with redirect_stdout(out), redirect_stderr(err):
            exec(compile(worker, "<worker>", "exec"), {})
        sys.stdin = sys.__stdin__
        text = out.getvalue()
        starts = [ln for ln in text.splitlines() if ln == start1 or ln == start2]
        ends = [
            ln for ln in text.splitlines() if ln == end1 + ":1" or ln == end2 + ":1"
        ]
        assert len(starts) == 2, module_name
        assert len(ends) == 2, module_name
        assert err.getvalue().count(WORKER_FAILURE_PREFIX) == 2, module_name
        assert "Traceback" not in err.getvalue(), module_name
        assert len(calls) == 2, module_name


def test_every_tool_worker_emits_single_marker_and_preserves_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module_name, worker_attr in _TOOL_WORKER_ADAPTERS:
        module = importlib.import_module(module_name)
        worker = getattr(module, worker_attr)
        results = iter(
            [
                _Completed(returncode=7, stdout="out1\n", stderr="err1\n"),
                _Completed(returncode=0, stdout="out2\n", stderr=""),
            ]
        )

        def _returning_fake_run(
            values: Iterator[_Completed],
        ) -> Any:
            def fake_run(*_args: object, **_kwargs: object) -> _Completed:
                return next(values)

            return fake_run

        monkeypatch.setattr(subprocess, "run", _returning_fake_run(results))
        start1 = encode_command_start("cmd-1")
        end1 = encode_command_end("cmd-1", 0)[:-2]
        start2 = encode_command_start("cmd-2")
        end2 = encode_command_end("cmd-2", 0)[:-2]
        out = io.StringIO()
        err = io.StringIO()
        sys.stdin = io.StringIO(
            _encode_packet(start1, end1, "status")
            + "\n"
            + _encode_packet(start2, end2, "status")
            + "\n"
        )
        sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/tool"]
        with redirect_stdout(out), redirect_stderr(err):
            exec(compile(worker, "<worker>", "exec"), {})
        sys.stdin = sys.__stdin__
        text = out.getvalue()
        assert text.count(end1 + ":7") == 1, module_name
        assert text.count(end2 + ":0") == 1, module_name
        assert "out1\n" in text, module_name
        assert "out2\n" in text, module_name
        assert "err1\n" in err.getvalue(), module_name
        assert WORKER_FAILURE_PREFIX not in err.getvalue(), module_name


_BUILDER_WORKER_ADAPTERS = [
    ("peep.aider_adapter", "_AIDER_WORKER"),
    ("peep.amp_adapter", "_AMP_WORKER"),
    ("peep.claude_code_adapter", "_CLAUDE_CODE_WORKER"),
    ("peep.codex_adapter", "_CODEX_WORKER"),
    ("peep.cursor_adapter", "_CURSOR_WORKER"),
    ("peep.gemini_cli_adapter", "_GEMINI_CLI_WORKER"),
    ("peep.opencode_adapter", "_OPENCODE_WORKER"),
]


def test_builder_worker_delivers_exact_contract_via_stdin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module_name, worker_attr in _BUILDER_WORKER_ADAPTERS:
        module = importlib.import_module(module_name)
        worker = getattr(module, worker_attr)
        delivered: list[str | None] = []

        def _capture(record: list[str | None]) -> Any:
            def fake_run(*_args: object, **kwargs: object) -> _Completed:
                record.append(kwargs.get("input"))
                return _Completed()

            return fake_run

        monkeypatch.setattr(subprocess, "run", _capture(delivered))
        contract1 = "  implement feature A\r\n\tthen verify  "
        contract2 = "run second contract"
        start1 = encode_command_start("cmd-1")
        end1 = encode_command_end("cmd-1", 0)[:-2]
        start2 = encode_command_start("cmd-2")
        end2 = encode_command_end("cmd-2", 0)[:-2]
        out = io.StringIO()
        err = io.StringIO()
        sys.stdin = io.StringIO(
            _encode_packet(start1, end1, contract1)
            + "\n"
            + _encode_packet(start2, end2, contract2)
            + "\n"
        )
        sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/tool"]
        with redirect_stdout(out), redirect_stderr(err):
            exec(compile(worker, "<worker>", "exec"), {})
        sys.stdin = sys.__stdin__
        assert delivered == [contract1, contract2], module_name
        text = out.getvalue()
        assert text.count(end1 + ":0") == 1, module_name
        assert text.count(end2 + ":0") == 1, module_name
        assert WORKER_FAILURE_PREFIX not in err.getvalue(), module_name


def test_builder_worker_single_marker_on_launch_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module_name, worker_attr in _BUILDER_WORKER_ADAPTERS:
        module = importlib.import_module(module_name)
        worker = getattr(module, worker_attr)
        delivered: list[str | None] = []

        def _raising_fake_run(record: list[str | None]) -> Any:
            def fake_run(*_args: object, **kwargs: object) -> Any:
                record.append(kwargs.get("input"))
                raise OSError("executable missing")

            return fake_run

        monkeypatch.setattr(subprocess, "run", _raising_fake_run(delivered))
        contract = "build it"
        start1 = encode_command_start("cmd-1")
        end1 = encode_command_end("cmd-1", 0)[:-2]
        out = io.StringIO()
        err = io.StringIO()
        sys.stdin = io.StringIO(_encode_packet(start1, end1, contract) + "\n")
        sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/tool"]
        with redirect_stdout(out), redirect_stderr(err):
            exec(compile(worker, "<worker>", "exec"), {})
        sys.stdin = sys.__stdin__
        assert delivered == [contract], module_name
        text = out.getvalue()
        assert text.count(end1 + ":1") == 1, module_name
        assert err.getvalue().count(WORKER_FAILURE_PREFIX) == 1, module_name
        assert "Traceback" not in err.getvalue(), module_name


def test_non_builder_worker_passes_no_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = importlib.import_module("peep.git_adapter")
    worker = module._GIT_WORKER
    delivered: list[str | None] = []

    def _capture(record: list[str | None]) -> Any:
        def fake_run(*_args: object, **kwargs: object) -> _Completed:
            record.append(kwargs.get("input"))
            return _Completed()

        return fake_run

    monkeypatch.setattr(subprocess, "run", _capture(delivered))
    start = encode_command_start("cmd-1")
    end_base = encode_command_end("cmd-1", 0)[:-2]
    out = io.StringIO()
    err = io.StringIO()
    sys.stdin = io.StringIO(_encode_packet(start, end_base, "status") + "\n")
    sys.argv = ["worker", _PACKAGE_DIR, "/usr/bin/tool"]
    with redirect_stdout(out), redirect_stderr(err):
        exec(compile(worker, "<worker>", "exec"), {})
    sys.stdin = sys.__stdin__
    assert delivered == [None]


def _running_adapter(
    monkeypatch: pytest.MonkeyPatch,
    module_name: str,
) -> tuple[Any, Any]:
    module = importlib.import_module(module_name)
    adapter_cls = getattr(module, module.__all__[0])
    source_type = module_name.rsplit(".", 1)[-1]
    adapter = adapter_cls(_make_session(), _make_factory(source_type))
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    fake = _FakeProcess(
        stdin=_FakeStdin(),
        stdout=_FakeStream([]),
        stderr=_FakeStream([]),
    )
    monkeypatch.setattr(module, "ProcessIO", lambda *a, **k: fake)
    adapter.start()
    adapter._lifecycle_events.clear()  # noqa: SLF001
    return adapter, fake


def test_every_adapter_completes_failure_marker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module_name, _worker_attr in _TOOL_WORKER_ADAPTERS:
        adapter, fake = _running_adapter(monkeypatch, module_name)
        command = _make_command(command_id="cmd-1", text="run")
        adapter.submit(command)
        diagnostic = WORKER_FAILURE_PREFIX + "executable missing\n"
        fake.stdout = _FakeStream(
            [
                encode_command_start("cmd-1") + "\n",
                encode_command_end("cmd-1", 1) + "\n",
            ]
        )
        fake.stderr = _FakeStream([diagnostic])
        events = adapter.poll()
        completed = [e for e in events if e.event_type == COMMAND_COMPLETED]
        observed = [e for e in events if e.event_type == COMMAND_OBSERVED]
        stderr_events = [e for e in events if e.event_type == OUTPUT_STDERR]
        assert len(observed) == 1, module_name
        assert len(completed) == 1, module_name
        assert completed[0].payload == {
            "command_id": "cmd-1",
            "exit_code": 1,
        }, module_name
        assert len(stderr_events) == 1, module_name
        assert stderr_events[0].payload == {"text": diagnostic}, module_name
        assert "cmd-1" not in adapter._pending_commands, module_name  # noqa: SLF001
        assert adapter.read_stderr() == [diagnostic], module_name
        adapter.submit(_make_command(command_id="cmd-2", text="run"))
        assert "cmd-2" in adapter._pending_commands, module_name  # noqa: SLF001