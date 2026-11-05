from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast
from uuid import uuid4

from peep.adapter import ExecutionAdapter
from peep.command import PeepCommand
from peep.events import (
    COMMAND_COMPLETED,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PeepEvent,
)
from peep.result import BuilderResult, is_blocked_report, is_completed_report
from peep.session import PeepSession

__all__ = ["BuilderSession"]


class _SessionedAdapter(ExecutionAdapter, Protocol):
    session: PeepSession


class BuilderSession:
    def __init__(
        self,
        adapter: ExecutionAdapter,
        event_sink: Callable[[PeepEvent], None] | None = None,
        *,
        contract_stdin: bool = True,
    ) -> None:
        self.adapter = adapter
        self._event_sink = event_sink
        self.contract_stdin = contract_stdin

    def _record_event(
        self,
        event: PeepEvent,
    ) -> None:
        if self._event_sink is not None:
            self._event_sink(event)

    def run_contract(
        self,
        contract: str,
    ) -> BuilderResult:
        if not self.contract_stdin:
            raise RuntimeError(
                "builder does not support deterministic stdin contract transport"
            )
        session = cast(_SessionedAdapter, self.adapter).session
        command = PeepCommand(
            command_id=str(uuid4()),
            session_id=session.session_id,
            command_text=contract,
            created_at=datetime.now(UTC),
            state="created",
        )
        self.adapter.start()
        exit_code = 0
        completed = False
        report = ""
        try:
            self.adapter.submit(command)
            while not completed:
                for event in self.adapter.poll():
                    self._record_event(event)
                    if event.event_type == OUTPUT_STDOUT:
                        sys.stdout.write(event.payload["text"])
                        sys.stdout.flush()
                        report += event.payload["text"]
                    elif event.event_type == OUTPUT_STDERR:
                        sys.stderr.write(event.payload["text"])
                        sys.stderr.flush()
                    elif event.event_type == COMMAND_COMPLETED:
                        exit_code = int(event.payload["exit_code"])
                        completed = True
                if not completed and not self.adapter.is_running():
                    raise RuntimeError(
                        "builder terminated before command completion"
                    )
            return BuilderResult(
                exit_code=exit_code,
                completed=is_completed_report(report),
                blocked=is_blocked_report(report),
                report=report,
            )
        finally:
            self.adapter.stop()
            for event in self.adapter.poll():
                self._record_event(event)

    def run_text(
        self,
        contract: str,
    ) -> BuilderResult:
        return self.run_contract(contract)

    def run_file(
        self,
        path: Path,
    ) -> BuilderResult:
        with path.open("r", encoding="utf-8") as handle:
            contents = handle.read()
        return self.run_text(contents)
