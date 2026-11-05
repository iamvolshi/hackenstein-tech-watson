"""Component registry contract.

The registry is the composition boundary: it binds contracts to concrete
implementations at composition time. Wiring is explicit; the engine holds no
hidden state and no globals. Implementations of this contract live at the
composition root, which is the only place concrete adapters are chosen.

Contracts are interfaces (abstract types), so the registry keys on ``type``
values rather than statically tying each key to an implementation type.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class RegistryError(RuntimeError):
    """Raised when a contract cannot be registered or resolved."""


class ComponentRegistry(ABC):
    """Contract for binding contracts to concrete implementations."""

    @abstractmethod
    def register(self, contract: type[Any], implementation: Any) -> None:
        """Bind a concrete implementation to a contract type."""

    @abstractmethod
    def resolve(self, contract: type[Any]) -> Any:
        """Resolve the implementation bound to a contract type."""
