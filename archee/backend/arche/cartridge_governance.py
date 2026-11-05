"""
Cartridge governance helpers.

Cartridges do not modify the ARCHE constitutional floor. They may carry
Municipal Code chapters that define the operating room built above that floor.

These helpers are structural only. They do not enforce behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .governance import MunicipalCodeChapter
from .runtime_governance import RuntimeGovernance


@dataclass(slots=True)
class CartridgeGovernanceProfile:
    """Governance profile carried by a cartridge.

    The profile holds cartridge-specific Municipal Code chapters. It does not
    touch the Constitution and does not execute enforcement.
    """

    cartridge_id: str
    municipal_code_chapters: list[MunicipalCodeChapter] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable cartridge governance profile."""
        return asdict(self)


def attach_cartridge_governance(
    runtime_governance: RuntimeGovernance,
    cartridge_profile: CartridgeGovernanceProfile | None,
) -> RuntimeGovernance:
    """Attach cartridge Municipal Code chapters to runtime governance.

    This mutates only the Municipal Code stack chapters. It does not modify the
    Constitution, enforce rules, select state/mode, or execute behavior.
    """
    runtime_governance.municipal_code_stack.chapters = (
        cartridge_profile.municipal_code_chapters if cartridge_profile else []
    )
    return runtime_governance
