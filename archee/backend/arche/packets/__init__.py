"""
Packet primitives for ARCHEngine.

Each packet family lives in its own module. The legacy
``backend.arche.packet`` module re-exports these names as the public
compatibility surface.
"""

from .engine_packet import EnginePacket
from .family_spec import PACKET_FAMILIES, PACKET_FAMILY_SPECS, PACKET_FAMILY_VERSION, PacketFamilySpec
from .raw_input import PACKET_ORIGINS, PACKET_VERSION, RawInput
from .sys64 import SYS64Packet
from .out128 import OUT128Packet
from .conf256 import CONF256Packet
from .trust128 import TRUST128Packet
from .pressure128 import PRESSURE128Packet
from .state128 import STATE128Packet
from .packet_broker_receipt import PacketBrokerReceipt
from .packet_trace import PacketTrace
from .persona_modulation import PERSONA_MODULATION_PACKET_VERSION, PersonaModulationPacket, build_persona_modulation_packet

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
    "PERSONA_MODULATION_PACKET_VERSION",
    "PersonaModulationPacket",
    "build_persona_modulation_packet",
]
