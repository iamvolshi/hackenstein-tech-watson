"""
Transcript Organ primitives for ARCHEngine.

Conversation transcripts are evidence, not cognition by themselves. Residents
consume TranscriptPackets; they do not each invent their own transcript access.
"""

from .transcript_packet import TranscriptPacket
from .transcript_organ import TranscriptOrgan

__all__ = ["TranscriptPacket", "TranscriptOrgan"]
