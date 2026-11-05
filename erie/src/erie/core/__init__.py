"""Engine core — orchestration and composition.

This package defines how subsystems are orchestrated and composed. It contains
no business logic. Dependency direction is inward: core depends on the public
contracts in ``erie.api`` and on its own composition contracts; it never
depends on adapters.
"""

from erie.core.container import Container
from erie.core.engine import Engine
from erie.core.lifecycle import Lifecycle, Managed
from erie.core.pipeline import Pipeline
from erie.core.registry import ComponentRegistry, RegistryError

__all__ = [
    "ComponentRegistry",
    "Container",
    "Engine",
    "Lifecycle",
    "Managed",
    "Pipeline",
    "RegistryError",
]
