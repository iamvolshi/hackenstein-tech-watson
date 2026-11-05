"""Lifecycle contracts.

Managed components expose ``start`` and ``stop``. The container starts managed
components in creation order (dependencies first) and stops them in reverse.
Lifecycle management is synchronous; asynchronous support can be added later
without changing the container's orchestration.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable


@runtime_checkable
class Managed(Protocol):
    """A component with lifecycle hooks.

    ``stop`` must tolerate being called on a component that never started (or
    is stopped once), so ``shutdown`` stays safe after a partial startup.
    """

    def start(self) -> None: ...

    def stop(self) -> None: ...


class Lifecycle(ABC):
    """Contract for starting and shutting down managed components."""

    @abstractmethod
    def start(self) -> None:
        """Start all managed components."""

    @abstractmethod
    def shutdown(self) -> None:
        """Stop all managed components, in reverse start order."""
