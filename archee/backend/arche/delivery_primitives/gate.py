"""Expression gate primitive."""

from __future__ import annotations

from .states import GateState


class ExpressionGate:
    """Release valve for paced expression.

    This is the mouth/cache valve. It can close when a new user packet arrives,
    preserving unreleased thought rather than dropping it.
    """

    def __init__(self) -> None:
        self.state = GateState.OPEN

    def open(self) -> GateState:
        self.state = GateState.OPEN
        return self.state

    def close(self) -> GateState:
        self.state = GateState.CLOSED
        return self.state

    def pause(self) -> GateState:
        self.state = GateState.PAUSED
        return self.state

    def can_release(self) -> bool:
        return self.state == GateState.OPEN
