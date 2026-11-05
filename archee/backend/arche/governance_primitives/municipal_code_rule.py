from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class MunicipalCodeRule:
    rule_id: str
    title: str
    description: str
    severity: str = "law"
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)
