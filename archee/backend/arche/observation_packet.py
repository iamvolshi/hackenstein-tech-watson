"""Observation packet primitives for ARCHEngine.

This module defines the debug/API representation for the first observation-layer
brick. It is not the final SYS64 binary carrier.

Ownership rules:
- PacketBroker creates ObservationPacket instances.
- Hounds flip bits in the hound bitfield.
- Lords write 0-9 stamps into their own slots.
- Whisperers write -2..+2 piggyback recommendations.
- Tribunal, ARK, MIF, and pressure pots are not implemented here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any
from uuid import UUID, uuid4


class LordIndex(IntEnum):
    """Stable Lord slot ordering for observation packets."""

    THREAT = 0
    PERCEPTION = 1
    RECALL = 2
    REASON = 3
    SOCIAL = 4
    REWARD = 5


class HoundDomain(IntEnum):
    """Eight-bit domain ranges inside the 64-bit hound bitfield."""

    THREAT = 0
    PERCEPTION = 8
    RECALL = 16
    REASON = 24
    SOCIAL = 32
    REWARD = 40
    RESERVED = 48


@dataclass(slots=True)
class ObservationHeader:
    """Debug/API header metadata for an observation packet."""

    packet_id: UUID = field(default_factory=uuid4)
    thread_id: UUID = field(default_factory=uuid4)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, str]:
        """Return a serializable header representation."""
        return {
            "packet_id": str(self.packet_id),
            "thread_id": str(self.thread_id),
            "timestamp": self.timestamp.isoformat(),
        }


class HoundBitfield:
    """64-bit field tracking hound detections across domains.

    Hounds only flip assigned bits from 0 to 1. They do not assign weight,
    confidence, judgment, or authority.
    """

    THREAT_RANGE = (0, 7)
    PERCEPTION_RANGE = (8, 15)
    RECALL_RANGE = (16, 23)
    REASON_RANGE = (24, 31)
    SOCIAL_RANGE = (32, 39)
    REWARD_RANGE = (40, 47)
    RESERVED_RANGE = (48, 63)

    def __init__(self, value: int = 0) -> None:
        if not 0 <= value < (1 << 64):
            raise ValueError("Hound bitfield value out of range [0, 2^64)")
        self._bits = int(value)

    def flip(self, bit_position: int) -> None:
        """Set a hound bit to 1."""
        self._validate_bit(bit_position)
        self._bits |= 1 << bit_position

    def is_set(self, bit_position: int) -> bool:
        """Return True when a hound bit is set."""
        self._validate_bit(bit_position)
        return bool(self._bits & (1 << bit_position))

    def get_value(self) -> int:
        """Return the raw 64-bit integer value."""
        return self._bits

    def to_hex(self) -> str:
        """Return the bitfield as fixed-width hexadecimal."""
        return f"0x{self._bits:016x}"

    @staticmethod
    def _validate_bit(bit_position: int) -> None:
        if not 0 <= bit_position < 64:
            raise ValueError(f"Bit position {bit_position} out of range [0, 63]")

    def __repr__(self) -> str:
        return f"HoundBitfield({self.to_hex()})"


class LordStamps:
    """Stamps from the six Lords.

    Values are 0-9:
    - 0 means not evaluated.
    - 1-9 are domain significance stamps.
    """

    LORD_THREAT = LordIndex.THREAT
    LORD_PERCEPTION = LordIndex.PERCEPTION
    LORD_RECALL = LordIndex.RECALL
    LORD_REASON = LordIndex.REASON
    LORD_SOCIAL = LordIndex.SOCIAL
    LORD_REWARD = LordIndex.REWARD

    def __init__(self, stamps: list[int] | None = None) -> None:
        self._stamps = [0] * 6 if stamps is None else list(stamps)
        if len(self._stamps) != 6:
            raise ValueError("Lord stamps must contain exactly 6 values")
        for value in self._stamps:
            self._validate_stamp(value)

    def set_stamp(self, lord_index: int | LordIndex, value: int) -> None:
        """Set one Lord's stamp."""
        idx = self._normalize_index(lord_index)
        self._validate_stamp(value)
        self._stamps[idx] = int(value)

    def get_stamp(self, lord_index: int | LordIndex) -> int:
        """Return one Lord's stamp."""
        idx = self._normalize_index(lord_index)
        return self._stamps[idx]

    def get_all(self) -> list[int]:
        """Return all Lord stamps."""
        return self._stamps.copy()

    @staticmethod
    def _validate_stamp(value: int) -> None:
        if not 0 <= int(value) <= 9:
            raise ValueError(f"Stamp value {value} out of range [0, 9]")

    @staticmethod
    def _normalize_index(lord_index: int | LordIndex) -> int:
        idx = int(lord_index)
        if not 0 <= idx < 6:
            raise ValueError(f"Lord index {lord_index} out of range [0, 5]")
        return idx

    def __repr__(self) -> str:
        return f"LordStamps({self._stamps})"


class WhispererPiggybacks:
    """Whisperer recommendations for each Lord.

    Values are -2..+2 and remain advisory only.
    """

    def __init__(self, piggybacks: list[int] | None = None) -> None:
        self._piggybacks = [0] * 6 if piggybacks is None else list(piggybacks)
        if len(self._piggybacks) != 6:
            raise ValueError("Whisperer piggybacks must contain exactly 6 values")
        for value in self._piggybacks:
            self._validate_piggyback(value)

    def set_piggyback(self, lord_index: int | LordIndex, value: int) -> None:
        """Set one advisory piggyback."""
        idx = self._normalize_index(lord_index)
        self._validate_piggyback(value)
        self._piggybacks[idx] = int(value)

    def get_piggyback(self, lord_index: int | LordIndex) -> int:
        """Return one advisory piggyback."""
        idx = self._normalize_index(lord_index)
        return self._piggybacks[idx]

    def get_all(self) -> list[int]:
        """Return all piggybacks."""
        return self._piggybacks.copy()

    @staticmethod
    def _validate_piggyback(value: int) -> None:
        if not -2 <= int(value) <= 2:
            raise ValueError(f"Piggyback value {value} out of range [-2, 2]")

    @staticmethod
    def _normalize_index(lord_index: int | LordIndex) -> int:
        idx = int(lord_index)
        if not 0 <= idx < 6:
            raise ValueError(f"Lord index {lord_index} out of range [0, 5]")
        return idx

    def __repr__(self) -> str:
        return f"WhispererPiggybacks({self._piggybacks})"


@dataclass(slots=True)
class ObservationPacket:
    """Complete debug/API observation packet structure."""

    header: ObservationHeader = field(default_factory=ObservationHeader)
    hound_bitfield: HoundBitfield = field(default_factory=HoundBitfield)
    lord_stamps: LordStamps = field(default_factory=LordStamps)
    whisperer_piggybacks: WhispererPiggybacks = field(default_factory=WhispererPiggybacks)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a serializable packet representation for debugging/API use."""
        return {
            "header": self.header.to_dict(),
            "hound_bitfield": self.hound_bitfield.get_value(),
            "hound_bitfield_hex": self.hound_bitfield.to_hex(),
            "lord_stamps": self.lord_stamps.get_all(),
            "whisperer_piggybacks": self.whisperer_piggybacks.get_all(),
            "metadata": self.metadata.copy(),
        }
