from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .member_view import TribunalMemberAuthority
from .versions import TRIBUNAL_AUTHORITY_VERSION


@dataclass(slots=True)
class TribunalAuthority:
    version: str = TRIBUNAL_AUTHORITY_VERSION
    consensus_level: int = 0
    forced_transition: bool = False
    state_authorized: bool = False
    mode_authorized: bool = False
    emergency_authorized: bool = False
    member_recommendations: list[TribunalMemberAuthority] = field(default_factory=list)
    excluded_evidence: list[dict[str, Any]] = field(default_factory=list)
    admissible_pressure: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
