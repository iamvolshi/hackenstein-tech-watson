"""Model teaching packet contracts.

Teach once.
Reinforce occasionally.
Live continuously.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class TeachingPacket:
    cartridge_version: str
    persona_name: str = "Brunel"
    identity_rules: tuple[str, ...] = ()
    vocabulary: tuple[str, ...] = ()
    definitions: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(slots=True)
class TeachingResult:
    worker_id: str
    cartridge_version: str
    taught: bool = False
    confidence: float = 1.0
    warnings: tuple[str, ...] = field(default_factory=tuple)
