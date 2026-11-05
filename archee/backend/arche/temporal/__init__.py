"""
Temporal Organ primitives for ARCHEngine.

Time awareness belongs in the heart engine. Residents consume temporal packets;
they do not each invent their own clock, cooling, trust, or state-drift logic.
"""

from .temporal_packet import TemporalPacket
from .temporal_organ import TemporalOrgan

__all__ = ["TemporalPacket", "TemporalOrgan"]
