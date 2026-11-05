from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class TribunalMemberAuthority:
    member: str
    watched_domains: tuple[str, ...] = ()
    recommended_state: str | None = None
    recommended_mode: str | None = None
    confidence: float = 0.0
    pressure: float = 0.0
    admissible: bool | None = None
    rationale_packet: dict[str, Any] = field(default_factory=dict)
