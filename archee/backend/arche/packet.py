"""
Packet Broker compatibility surface for ARCHEngine.

Packet primitives now live in ``backend.arche.packets`` with one packet family
per module. This module remains as the stable public import surface so existing
code can continue to import from ``backend.arche.packet``.

These objects are structural only. They do not parse, interpret, route, enforce,
or execute behavior yet.
"""

from __future__ import annotations

from .packets import (
    CONF256Packet,
    EnginePacket,
    OUT128Packet,
    PACKET_FAMILIES,
    PACKET_FAMILY_SPECS,
    PACKET_FAMILY_VERSION,
    PACKET_ORIGINS,
    PACKET_VERSION,
    PRESSURE128Packet,
    STATE128Packet,
    SYS64Packet,
    TRUST128Packet,
    PacketBrokerReceipt,
    PacketFamilySpec,
    PacketTrace,
    RawInput,
)

__all__ = [
    "PACKET_VERSION",
    "PACKET_ORIGINS",
    "PACKET_FAMILY_VERSION",
    "PACKET_FAMILIES",
    "PACKET_FAMILY_SPECS",
    "RawInput",
    "EnginePacket",
    "PacketFamilySpec",
    "SYS64Packet",
    "OUT128Packet",
    "CONF256Packet",
    "TRUST128Packet",
    "PRESSURE128Packet",
    "STATE128Packet",
    "PacketBrokerReceipt",
    "PacketTrace",
]
