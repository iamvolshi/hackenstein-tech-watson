"""
Deprecated compatibility layer.

The former Judgment Engine language has been replaced by:

- The Chamber
- The Lords
- LordOpinion
- LordProfile
- ChamberFrame

Keep this module temporarily so older imports do not break during migration.
New code should import from backend.arche.chamber.
"""

from __future__ import annotations

from .chamber import (
    CHAMBER_VERSION,
    LORD_DOMAINS,
    ChamberFrame,
    LordOpinion,
    LordProfile,
    default_lords,
)

JUDGMENT_VERSION = CHAMBER_VERSION
JUDGMENT_DOMAINS = LORD_DOMAINS

JudgmentOpinion = LordOpinion
JudgmentEngineProfile = LordProfile
JudgmentFrame = ChamberFrame


def default_judgment_engines() -> list[LordProfile]:
    """Deprecated alias for default_lords()."""
    return default_lords()
