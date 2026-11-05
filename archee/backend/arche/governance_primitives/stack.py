from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .base_code import BaseMunicipalCode
from .chapter import MunicipalCodeChapter


@dataclass(slots=True)
class MunicipalCodeStack:
    base_code: BaseMunicipalCode = field(default_factory=lambda: default_stack_base())
    chapters: list[MunicipalCodeChapter] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_stack_base() -> BaseMunicipalCode:
    from .defaults import default_base_municipal_code

    return default_base_municipal_code()
