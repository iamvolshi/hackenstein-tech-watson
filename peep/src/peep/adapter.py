from __future__ import annotations

from typing import Protocol

from peep.command import PeepCommand
from peep.events import PeepEvent


class ExecutionAdapter(Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...

    def is_running(self) -> bool: ...

    def submit(self, command: PeepCommand) -> None: ...

    def poll(self) -> list[PeepEvent]: ...
