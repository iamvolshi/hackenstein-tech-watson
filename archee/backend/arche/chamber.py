"""
Compatibility facade for Chamber primitives.

The Chamber primitives live in backend.arche.chamber_primitives.
This module preserves the original public import surface.
Do not add new Chamber domain logic here.
"""

from __future__ import annotations

from .chamber_primitives import (
    CHAMBER_VERSION,
    LORD_DOMAINS,
    ChamberFrame,
    LordOpinion,
    LordProfile,
    build_chamber_frame_from_observation,
    default_lords,
)

__all__ = [
    "CHAMBER_VERSION",
    "LORD_DOMAINS",
    "LordOpinion",
    "LordProfile",
    "ChamberFrame",
    "default_lords",
    "build_chamber_frame_from_observation",
]
