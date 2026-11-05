from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .municipal_code_rule import MunicipalCodeRule
from .versions import MUNICIPAL_CODE_VERSION


@dataclass(slots=True)
class MunicipalCodeChapter:
    cartridge_id: str
    version: str = MUNICIPAL_CODE_VERSION
    rules: list[MunicipalCodeRule] = field(default_factory=list)
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
