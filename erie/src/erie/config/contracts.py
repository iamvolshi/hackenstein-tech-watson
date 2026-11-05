"""Configuration contracts.

Configuration is explicit and validated. Applications supply configuration
that selects concrete adapters at the composition root; the engine never
discovers or parses configuration on its own.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Configuration(ABC):
    """Read-only view of resolved configuration."""

    @abstractmethod
    def get(self, key: str, default: Any = None) -> Any:
        """Read a configuration value by key."""


class ConfigLoader(ABC):
    """Contract for loading configuration from a source.

    Concrete loaders (environment, files, remote sources) are adapters that
    implement this contract.
    """

    @abstractmethod
    def load(self) -> Configuration:
        """Load and return a validated configuration."""
