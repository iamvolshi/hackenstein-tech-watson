from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from .posture import TribunalAuthority
from .stack import MunicipalCodeStack


@dataclass(slots=True)
class TribunalVerdict:
    packet_id: str
    admissible: bool | None = None
    selected_state: str | None = None
    selected_mode: str | None = None
    authority: TribunalAuthority = field(default_factory=TribunalAuthority)
    municipal_code_stack: MunicipalCodeStack = field(default_factory=MunicipalCodeStack)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
