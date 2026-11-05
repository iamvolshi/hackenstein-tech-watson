"""
Runtime governance bridge for ARCHEngine.

This module binds the constitutional floor, Municipal Code stack, and Tribunal
authority into a single inert runtime governance object. It does not enforce
behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .constitution import Constitution, default_constitution
from .governance import MunicipalCodeStack, TribunalAuthority


@dataclass(slots=True)
class RuntimeGovernance:
    """Inert governance posture attached to an ARCHE runtime.

    Constitution is the floor.
    Municipal Code Stack is the operating law above the floor.
    Tribunal Authority is the current authority posture.
    Nothing executes behavior here.
    """

    constitution: Constitution = field(default_factory=default_constitution)
    municipal_code_stack: MunicipalCodeStack = field(default_factory=MunicipalCodeStack)
    tribunal_authority: TribunalAuthority = field(default_factory=TribunalAuthority)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable governance snapshot."""
        return asdict(self)
