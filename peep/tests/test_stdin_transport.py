from __future__ import annotations

import io
import sys
from pathlib import Path

from peep.builder import BuilderSession
from peep.factory import EventFactory
from peep.result import BuilderResult


class _FakeSession:
    session_id = "session-1"


class _FakeAdapter:
    def __init__(self, session, event_factory) -> None:
        self.session = session
        self._factory = event_factory
        self.submitted = None
        self.started = False
        self.stopped = False
        self._completed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def submit(self, command) -> None:
        self.submitted = command

    def poll(self):
        if self._completed:
            return []
        self._completed = True
        return [
            self._factory.create(
                "command.completed",
                payload={
                    "command_id": self.submitted.command_id,
                    "exit_code": 0,
                },
            )
        ]


def _make_builder() -> tuple[BuilderSession, _FakeAdapter]:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FakeAdapter(_FakeSession(), factory)
    return BuilderSession(adapter), adapter


def test_run_text_delegates_to_run_contract(monkeypatch) -> None:
    builder, _ = _make_builder()
    result = BuilderResult(
        exit_code=0, completed=False, blocked=False, report=""
    )
    monkeypatch.setattr(builder, "run_contract", lambda contract: result)
    assert builder.run_text("contract") is result


def test_run_text_forwards_contract() -> None:
    builder, adapter = _make_builder()
    builder.run_text("the contract")
    assert adapter.submitted.command_text == "the contract"


def _run_cli_build(
    monkeypatch,
    stdin_bytes: bytes,
    result: BuilderResult,
    tmp_path: Path,
    extra: list[str] | None = None,
) -> tuple[int, str, str]:
    import peep.cli as cli

    monkeypatch.chdir(tmp_path)
    from peep.builders import get_builder

    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )

    received: list[str] = []

    class FakeBuilderSession:
        def __init__(self, adapter, event_sink=None):
            pass

        def run_text(self, contract):
            received.append(contract)
            return result

        def run_file(self, path):
            raise AssertionError("run_file must not be used for stdin")

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    old_stdin = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(stdin_bytes))
    out = io.StringIO()
    err = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        args = ["build", "--stdin"]
        if extra:
            args.extend(extra)
        code = cli.main(args)
        return code, out.getvalue(), err.getvalue()
    finally:
        sys.stdin = old_stdin
        sys.stdout, sys.stderr = old_out, old_err


def _ok_result() -> BuilderResult:
    return BuilderResult(
        exit_code=0, completed=False, blocked=False, report=""
    )


def test_stdin_utf8(
    monkeypatch,
    tmp_path: Path,
) -> None:
    code, _, _ = _run_cli_build(monkeypatch, b"hello", _ok_result(), tmp_path)
    assert code == 0


def test_stdin_unicode(
    monkeypatch,
    tmp_path: Path,
) -> None:
    code, _, _ = _run_cli_build(
        monkeypatch,
        "\u00e9\u4e2d".encode("utf-8"),
        _ok_result(),
        tmp_path,
    )
    assert code == 0


def test_stdin_empty_input(
    monkeypatch,
    tmp_path: Path,
) -> None:
    code, _, _ = _run_cli_build(monkeypatch, b"", _ok_result(), tmp_path)
    assert code == 0


def test_stdin_multiline_markdown(
    monkeypatch,
    tmp_path: Path,
) -> None:
    contract = "# Title\n\n**bold**\n"
    code, _, _ = _run_cli_build(
        monkeypatch, contract.encode("utf-8"), _ok_result(), tmp_path
    )
    assert code == 0


def test_stdin_preserved_indentation(
    monkeypatch,
    tmp_path: Path,
) -> None:
    contract = "  indented\n\t tabbed\n"
    code, _, _ = _run_cli_build(
        monkeypatch, contract.encode("utf-8"), _ok_result(), tmp_path
    )
    assert code == 0


def test_stdin_preserved_blank_lines(
    monkeypatch,
    tmp_path: Path,
) -> None:
    contract = "a\n\n\nb\n"
    code, _, _ = _run_cli_build(
        monkeypatch, contract.encode("utf-8"), _ok_result(), tmp_path
    )
    assert code == 0


def test_stdin_preserved_trailing_newline(
    monkeypatch,
    tmp_path: Path,
) -> None:
    code, _, _ = _run_cli_build(monkeypatch, b"line\n", _ok_result(), tmp_path)
    assert code == 0


def test_stdin_preserved_missing_trailing_newline(
    monkeypatch,
    tmp_path: Path,
) -> None:
    code, _, _ = _run_cli_build(monkeypatch, b"line", _ok_result(), tmp_path)
    assert code == 0


def _setup_builder_resolution(monkeypatch) -> None:
    from peep.builders import get_builder

    monkeypatch.setattr("peep.cli.is_builder_installed", lambda _b: True)
    monkeypatch.setattr(
        "peep.cli.load_preferred_builder", lambda: get_builder("opencode")
    )
    monkeypatch.setattr(
        "peep.cli.get_builder", lambda name: get_builder(name)
    )


def test_stdin_decode_failure_builder_never_starts(
    monkeypatch,
) -> None:
    import peep.cli as cli

    _setup_builder_resolution(monkeypatch)
    started: list[bool] = []

    class FakeBuilderSession:
        def __init__(self, adapter, event_sink=None):
            started.append(True)

    monkeypatch.setattr("peep.cli.BuilderSession", FakeBuilderSession)
    old_stdin = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe"))
    out = io.StringIO()
    err = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.main(["build", "--stdin"])
    finally:
        sys.stdin = old_stdin
        sys.stdout, sys.stderr = old_out, old_err
    assert code == 1
    assert started == []


def test_stdin_decode_failure_stderr_original_exception(
    monkeypatch,
) -> None:
    import peep.cli as cli

    _setup_builder_resolution(monkeypatch)
    monkeypatch.setattr("peep.cli.BuilderSession", object)
    old_stdin = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe"))
    out = io.StringIO()
    err = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.main(["build", "--stdin"])
    finally:
        sys.stdin = old_stdin
        sys.stdout, sys.stderr = old_out, old_err
    assert code == 1
    assert "utf-8" in err.getvalue()


def test_stdin_decode_failure_exit_code_one(
    monkeypatch,
) -> None:
    import peep.cli as cli

    _setup_builder_resolution(monkeypatch)
    monkeypatch.setattr("peep.cli.BuilderSession", object)
    old_stdin = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(b"\xff\xfe"))
    out = io.StringIO()
    err = io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.main(["build", "--stdin"])
    finally:
        sys.stdin = old_stdin
        sys.stdout, sys.stderr = old_out, old_err
    assert code == 1
