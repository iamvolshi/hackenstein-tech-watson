"""
Chamber primitive exports for ARCHEngine.

The Chamber convenes the Lords. Public imports should prefer this package for
new code, while backend.arche.chamber remains a compatibility facade.
"""

from .version import CHAMBER_VERSION
from .domains import LORD_DOMAINS
from .lord_opinion import LordOpinion
from .lord_profile import LordProfile, default_lords
from .chamber_frame import ChamberFrame
from .observation_handoff import build_chamber_frame_from_observation

__all__ = [
    "CHAMBER_VERSION",
    "LORD_DOMAINS",
    "LordOpinion",
    "LordProfile",
    "ChamberFrame",
    "default_lords",
    "build_chamber_frame_from_observation",
]
