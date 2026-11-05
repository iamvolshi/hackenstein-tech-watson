"""Meaning continent primitives for ARCHEngine.

This package owns inert meaning surfaces between reflection and attention.

Impression owns lingering associations.
Myth owns narrative assumptions.
MeaningRecord owns candidate significance.
MeaningPressureField owns current pressure signals.

These primitives do not retrieve, store transcripts, decide behavior, mutate
archives, write myths from reflection, or allocate attention.
"""

from __future__ import annotations

from .impression import ImpressionRecord, create_impression_record
from .meaning_pressure import MeaningPressure, create_meaning_pressure
from .meaning_record import MeaningRecord, create_meaning_record
from .myth import MythRecord, create_myth_record
from .pressure_field import MeaningPressureField, create_meaning_pressure_field
from .pressure_kinds import MeaningPressureKind
from .shared import MEANING_VERSION, now_utc_iso
from .sources import MeaningSource

__all__ = [
    "MEANING_VERSION",
    "now_utc_iso",
    "MeaningSource",
    "MeaningPressureKind",
    "ImpressionRecord",
    "MythRecord",
    "MeaningRecord",
    "MeaningPressure",
    "MeaningPressureField",
    "create_impression_record",
    "create_myth_record",
    "create_meaning_record",
    "create_meaning_pressure",
    "create_meaning_pressure_field",
]
