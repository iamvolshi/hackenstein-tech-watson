from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import peep
from peep.builder import BuilderSession
from peep.events import OUTPUT_STDOUT
from peep.factory import EventFactory
from peep.result import BuilderResult, is_blocked_report, is_completed_report


def test_builder_result_frozen() -> None:
    result = BuilderResult(exit_code=0, completed=False, blocked=False, report="")
    try:
        result.exit_code = 1  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("expected FrozenInstanceError")


def test_builder_result_uses_slots() -> None:
    assert "__slots__" in BuilderResult.__dict__


def test_builder_result_exact_fields() -> None:
    result = BuilderResult(exit_code=2, completed=True, blocked=False, report="r")
    assert result.exit_code == 2
    assert result.completed is True
    assert result.blocked is False
    assert result.report == "r"


def test_detection_canonical_completion() -> None:
    report = "PEEP-OCME-038 complete.\nAll done.\n"
    assert is_completed_report(report) is True


def test_detection_canonical_blocked() -> None:
    report = "BLOCKED:\nsome reason\n"
    assert is_blocked_report(report) is True


def test_detection_unrelated_output() -> None:
    report = "hello world\n"
    assert is_completed_report(report) is False
    assert is_blocked_report(report) is False


def test_detection_partial_completion() -> None:
    report = "PEEP-OCME-038\nwithout complete marker\n"
    assert is_completed_report(report) is False


def test_detection_completion_requires_first_line_prefix() -> None:
    report = "x PEEP-OCME-038\ncomplete.\n"
    assert is_completed_report(report) is False


def test_detection_blocked_requires_first_line_prefix() -> None:
    report = "x BLOCKED:\nsomething\n"
    assert is_blocked_report(report) is False


def test_detection_case_sensitive() -> None:
    report = "peep-ocme-038 complete.\n"
    assert is_completed_report(report) is False
    blocked = "blocked:\nsomething\n"
    assert is_blocked_report(blocked) is False


def test_detection_completion_marker_must_be_present() -> None:
    report = "PEEP-OCME-038\ncomplete\n"
    assert is_completed_report(report) is False


class _FakeSession:
    session_id = "session-1"


class _FakeAdapter:
    def __init__(self, session, event_factory) -> None:
        self.session = session
        self._factory = event_factory
        self.started = False
        self.stopped = False
        self.submitted = None
        self._events: list = []

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def submit(self, command) -> None:
        self.submitted = command

    def poll(self):
        events = list(self._events)
        self._events = []
        return events


def _builder_with_events(
    stdout_lines: list[str], exit_code: int = 0
) -> tuple[BuilderSession, _FakeAdapter]:
    factory = EventFactory(
        session_id="session-1", source_type="git", source_id="git-1"
    )
    adapter = _FakeAdapter(_FakeSession(), factory)
    events = [
        factory.create(OUTPUT_STDOUT, payload={"text": line})
        for line in stdout_lines
    ]
    completed = factory.create(
        "command.completed",
        payload={"command_id": "cmd-1", "exit_code": exit_code},
    )
    adapter._events = events + [completed]
    return BuilderSession(adapter), adapter


def test_run_contract_completion_result() -> None:
    builder, _ = _builder_with_events(["PEEP-OCME-038 complete.\n"])
    result = builder.run_contract("contract")
    assert result.completed is True
    assert result.blocked is False


def test_run_contract_blocked_result() -> None:
    builder, _ = _builder_with_events(["BLOCKED:\n"])
    result = builder.run_contract("contract")
    assert result.completed is False
    assert result.blocked is True


def test_run_contract_unknown_result() -> None:
    builder, _ = _builder_with_events(["ordinary output\n"])
    result = builder.run_contract("contract")
    assert result.completed is False
    assert result.blocked is False


def test_run_contract_report_preserved() -> None:
    lines = ["PEEP-OCME-038 complete.\n", "second line\n", "  indented\n"]
    builder, _ = _builder_with_events(lines)
    result = builder.run_contract("contract")
    assert result.report == "".join(lines)


def test_run_contract_exit_code_preserved() -> None:
    builder, _ = _builder_with_events(["BLOCKED:\n"], exit_code=7)
    result = builder.run_contract("contract")
    assert result.exit_code == 7


def test_run_file_returns_result(tmp_path: Path) -> None:
    path = tmp_path / "contract.md"
    path.write_text("PEEP-OCME-038 complete.\n", encoding="utf-8")
    builder, _ = _builder_with_events(["PEEP-OCME-038 complete.\n"])
    result = builder.run_file(path)
    assert isinstance(result, BuilderResult)
    assert result.completed is True


def test_package_export_references_canonical_result() -> None:
    assert peep.BuilderResult is BuilderResult
